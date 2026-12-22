#include "GardenRules.h"

#include "PlantCatalog.h"

namespace GardenRules
{
namespace
{
	constexpr float Hour = 3600.f;

	// Balance. Rates are points per hour.
	constexpr float WaterLoss = 100.f / 24.f;
	constexpr float ComfortWater = 30.f;
	constexpr float DryDamage = 1.4f;
	constexpr float AphidDamage = 0.7f;
	constexpr float VitalityRegen = 4.f;
	constexpr float GrowthRate = 4.f;
	constexpr float EnergyRegen = 15.f;
	constexpr float AphidMeanHours = 16.f;
	constexpr float BeeHours = 3.f;
	constexpr float FreeSeedHours = 8.f;
	constexpr int32 FreeSeedLimit = 3;
	constexpr int32 SeedLimit = 30;
	constexpr float MerchantHours = 3.f;
	constexpr float PollinationGrowth = 8.f;
	constexpr float FightEnergy = 25.f;

	const TCHAR* const RarityNames[] = { TEXT("Обычное"), TEXT("Редкое"), TEXT("Эпическое"), TEXT("Легендарное"), TEXT("МИФИЧЕСКОЕ") };
	const float RarityPower[] = { 100.f, 130.f, 170.f, 230.f, 320.f };

	const int32 SeedPrice[] = { 10, 30, 90, 260, 700 };

	const TCHAR* const MerchantNames[] = {
		TEXT("Одноглазый Жмых с Ржавой орбиты"), TEXT("Мадам Пыльца из туманности Вдов"), TEXT("Братья Сучковы, рейс без номера"),
		TEXT("Тихий Корень, система неизвестна"), TEXT("Капитан Компост, списан с флота")
	};
	constexpr int32 MerchantCount = sizeof(MerchantNames) / sizeof(MerchantNames[0]);

	struct FTraitInfo
	{
		const TCHAR* Name;
		float Thirst;
		float Rest;
		float Power;
		float Pollination;
	};

	const FTraitInfo Traits[] = {
		{ TEXT("Спокойный"),      1.0f, 1.0f, 1.00f, 1.f },
		{ TEXT("Водохлёб"),       1.5f, 1.0f, 1.15f, 1.f },
		{ TEXT("Неприхотливый"),  0.6f, 1.0f, 0.95f, 1.f },
		{ TEXT("Соня"),           1.0f, 0.6f, 1.10f, 1.f },
		{ TEXT("Живчик"),         1.0f, 1.5f, 1.00f, 1.f },
		{ TEXT("Любимчик пчёл"),  1.0f, 1.0f, 1.00f, 2.f }
	};

	constexpr int32 TraitCount = sizeof(Traits) / sizeof(Traits[0]);

	float Percent(float Value)
	{
		return FMath::Clamp(Value, 0.f, 100.f);
	}

	FGardenPlant* Find(FGardenState& State, int32 Pot)
	{
		return State.Pots.IsValidIndex(Pot) && State.Pots[Pot].bOccupied ? &State.Pots[Pot] : nullptr;
	}

	void SanitizePlant(FGardenPlant& Plant)
	{
		Plant.Species = FMath::Clamp(Plant.Species, 0, PlantCatalog::SpeciesCount - 1);
		Plant.Trait = FMath::Clamp(Plant.Trait, 0, TraitCount - 1);
		for (int32& Ability : Plant.Abilities)
		{
			Ability = FMath::Clamp(Ability, 0, PlantCatalog::AbilityCount - 1);
		}
	}

	FGardenPlant Generate(const FGardenSeed& Seed, FRandomStream& Random)
	{
		FGardenPlant Plant;
		Plant.bOccupied = true;
		Plant.Trait = Random.RandRange(0, TraitCount - 1);

		// An ordinary seed can still surprise.
		const float Roll = Random.FRand();
		const EPlantRarity Rolled = Roll < 0.003f ? EPlantRarity::Mythic
			: Roll < 0.02f ? EPlantRarity::Legendary
			: Roll < 0.11f ? EPlantRarity::Epic
			: Roll < 0.35f ? EPlantRarity::Rare
			: EPlantRarity::Common;
		Plant.Rarity = Rolled > Seed.MinRarity ? Rolled : Seed.MinRarity;

		// Half of the legendary and all mythic plants are species that cannot be found otherwise.
		const bool bUnique = Plant.Rarity == EPlantRarity::Mythic || (Plant.Rarity == EPlantRarity::Legendary && Random.FRand() < 0.5f);
		Plant.Species = bUnique
			? Random.RandRange(PlantCatalog::CommonSpeciesCount, PlantCatalog::SpeciesCount - 1)
			: Random.RandRange(0, PlantCatalog::CommonSpeciesCount - 1);

		if (Seed.InheritedAbility != INDEX_NONE)
		{
			Plant.Abilities.Add(FMath::Clamp(Seed.InheritedAbility, 0, PlantCatalog::AbilityCount - 1));
		}
		if (Plant.Rarity == EPlantRarity::Mythic)
		{
			Plant.Abilities.AddUnique(Random.RandRange(PlantCatalog::CommonAbilityCount, PlantCatalog::AbilityCount - 1));
		}
		const int32 Wanted = Plant.Rarity >= EPlantRarity::Epic ? 3 : 2;
		while (Plant.Abilities.Num() < Wanted)
		{
			Plant.Abilities.AddUnique(Random.RandRange(0, PlantCatalog::CommonAbilityCount - 1));
		}
		return Plant;
	}

	void Restock(FGardenState& State, FRandomStream& Random)
	{
		State.Merchant = Random.RandRange(0, MerchantCount - 1);
		State.MerchantTimer = MerchantHours * Hour;
		State.Offers.SetNum(0);

		FMerchantOffer Contraband;
		Contraband.Goods = EMerchantGoods::Contraband;
		Contraband.Price = 25;
		State.Offers.Add(Contraband);

		FMerchantOffer Common;
		Common.Seed.MinRarity = Random.FRand() < 0.7f ? EPlantRarity::Rare : EPlantRarity::Epic;
		Common.Price = SeedPrice[static_cast<int32>(Common.Seed.MinRarity)];
		State.Offers.Add(Common);

		// The showpiece: usually too expensive, worth saving for.
		FMerchantOffer Showpiece;
		Showpiece.Seed.MinRarity = Random.FRand() < 0.12f ? EPlantRarity::Mythic : Random.FRand() < 0.4f ? EPlantRarity::Legendary : EPlantRarity::Epic;
		Showpiece.Price = SeedPrice[static_cast<int32>(Showpiece.Seed.MinRarity)];
		State.Offers.Add(Showpiece);

		FGardenSeed GrownSeed;
		GrownSeed.MinRarity = RollRarity(Random, true, 0);
		FMerchantOffer Grown;
		Grown.Goods = EMerchantGoods::Plant;
		Grown.Plant = Generate(GrownSeed, Random);
		Grown.Plant.Growth = 60.f;
		Grown.Price = SeedPrice[static_cast<int32>(Grown.Plant.Rarity)] * 3 / 2;
		State.Offers.Add(Grown);
	}

	void MoveToHerbarium(FGardenState& State, int32 Pot)
	{
		FHerbariumEntry Entry;
		Entry.Plant = State.Pots[Pot];
		State.Herbarium.Add(Entry);
		State.Pots[Pot] = FGardenPlant();
	}

	void StepPlant(FGardenPlant& Plant, float Hours, FRandomStream& Random)
	{
		const FTraitInfo& Trait = Traits[Plant.Trait];
		Plant.Water = Percent(Plant.Water - WaterLoss * Trait.Thirst * Hours);

		if (!Plant.bAphids && Random.FRand() < Hours / AphidMeanHours)
		{
			Plant.bAphids = true;
		}

		const bool bComfortable = Plant.Water > ComfortWater && !Plant.bAphids;
		float VitalityChange = bComfortable ? VitalityRegen : 0.f;
		if (Plant.Water <= 0.f)
		{
			VitalityChange -= DryDamage;
		}
		if (Plant.bAphids)
		{
			VitalityChange -= AphidDamage;
		}
		Plant.Vitality = Percent(Plant.Vitality + VitalityChange * Hours);

		if (bComfortable)
		{
			Plant.Growth = Percent(Plant.Growth + GrowthRate * Hours);
		}
		if (!Plant.bNeedsCare)
		{
			const float Comfort = bComfortable ? 1.f : 0.5f;
			Plant.Energy = Percent(Plant.Energy + EnergyRegen * Trait.Rest * Comfort * Hours);
		}
	}
}

void InitNewGarden(FGardenState& State)
{
	State = FGardenState();
	State.Pots.SetNum(PotCount);
	State.Seeds.SetNum(FreeSeedLimit);
	State.FreeSeedCooldown = FreeSeedHours * Hour;
}

void Sanitize(FGardenState& State)
{
	// Never shrink: extra pots may hold plants.
	if (State.Pots.Num() < PotCount)
	{
		State.Pots.SetNum(PotCount);
	}
	for (FGardenPlant& Plant : State.Pots)
	{
		SanitizePlant(Plant);
	}
	for (FHerbariumEntry& Entry : State.Herbarium)
	{
		SanitizePlant(Entry.Plant);
	}
	for (FMerchantOffer& Offer : State.Offers)
	{
		SanitizePlant(Offer.Plant);
	}
}

void Advance(FGardenState& State, double Seconds, FRandomStream& Random)
{
	if (State.Offers.Num() == 0)
	{
		Restock(State, Random);
	}
	if (State.bVacation)
	{
		return;
	}

	constexpr double MaxStep = 600.0;
	constexpr double MaxAbsence = 60.0 * 24.0 * 3600.0;
	double Left = FMath::Clamp(Seconds, 0.0, MaxAbsence);
	while (Left > 0.0)
	{
		const float Step = static_cast<float>(FMath::Min(Left, MaxStep));
		Left -= Step;

		State.BeeCooldown = FMath::Max(0.f, State.BeeCooldown - Step);

		State.MerchantTimer -= Step;
		if (State.MerchantTimer <= 0.f)
		{
			Restock(State, Random);
		}

		if (State.Seeds.Num() < FreeSeedLimit)
		{
			State.FreeSeedCooldown -= Step;
			if (State.FreeSeedCooldown <= 0.f)
			{
				State.Seeds.Add(FGardenSeed());
				State.FreeSeedCooldown = FreeSeedHours * Hour;
			}
		}

		for (int32 Pot = 0; Pot < State.Pots.Num(); ++Pot)
		{
			if (State.Pots[Pot].bOccupied)
			{
				StepPlant(State.Pots[Pot], Step / Hour, Random);
				if (State.Pots[Pot].Vitality <= 0.f)
				{
					MoveToHerbarium(State, Pot);
				}
			}
		}
	}
}

FString PlantSeed(FGardenState& State, int32 Pot, FRandomStream& Random)
{
	if (!State.Pots.IsValidIndex(Pot) || State.Pots[Pot].bOccupied || State.Seeds.Num() == 0)
	{
		return TEXT("Нужны семечко и свободный горшок");
	}
	// Inherited seeds are added last, so they are planted first.
	const FGardenSeed Seed = State.Seeds.Last();
	State.Seeds.RemoveAt(State.Seeds.Num() - 1);
	State.Pots[Pot] = Generate(Seed, Random);
	return FString::Printf(TEXT("Проросло: %s! %s"), *Name(State.Pots[Pot]), RarityName(State.Pots[Pot].Rarity));
}

FString Water(FGardenState& State, int32 Pot)
{
	FGardenPlant* Plant = Find(State, Pot);
	if (!Plant)
	{
		return FString();
	}
	Plant->Water = 100.f;
	return FString::Printf(TEXT("%s: напилось вдоволь"), *Name(*Plant));
}

FString RemoveAphids(FGardenState& State, int32 Pot)
{
	FGardenPlant* Plant = Find(State, Pot);
	if (!Plant || !Plant->bAphids)
	{
		return FString();
	}
	Plant->bAphids = false;
	return FString::Printf(TEXT("%s: тля убрана"), *Name(*Plant));
}

FString Pollinate(FGardenState& State, int32 Pot)
{
	FGardenPlant* Plant = Find(State, Pot);
	if (!Plant || State.BeeCooldown > 0.f)
	{
		return TEXT("Пчёлка ещё спит");
	}
	Plant->Growth = Percent(Plant->Growth + PollinationGrowth * Traits[Plant->Trait].Pollination);
	State.BeeCooldown = BeeHours * Hour;
	return FString::Printf(TEXT("Пчёлка проснулась и опылила: %s"), *Name(*Plant));
}

FString Tend(FGardenState& State, int32 Pot)
{
	FGardenPlant* Plant = Find(State, Pot);
	if (!Plant || !Plant->bNeedsCare)
	{
		return FString();
	}
	Plant->bNeedsCare = false;
	Plant->Vitality = Percent(Plant->Vitality + 5.f);
	return FString::Printf(TEXT("%s: раны обработаны, теперь отдыхает"), *Name(*Plant));
}

EPlantRarity RollRarity(FRandomStream& Random, bool bBoss, int32 Pity)
{
	const float Bonus = 0.01f * FMath::Max(0, Pity - 5);
	const float Mythic = bBoss ? 0.03f : 0.005f;
	const float Legendary = Mythic + (bBoss ? 0.14f : 0.035f) + Bonus;
	const float Epic = Legendary + (bBoss ? 0.38f : 0.11f);
	const float Rare = Epic + (bBoss ? 1.f : 0.3f);

	const float Roll = Random.FRand();
	return Roll < Mythic ? EPlantRarity::Mythic
		: Roll < Legendary ? EPlantRarity::Legendary
		: Roll < Epic ? EPlantRarity::Epic
		: Roll < Rare ? EPlantRarity::Rare
		: EPlantRarity::Common;
}

bool AddSeed(FGardenState& State, const FGardenSeed& Seed)
{
	if (State.Seeds.Num() >= SeedLimit)
	{
		return false;
	}
	State.Seeds.Add(Seed);
	return true;
}

FString Buy(FGardenState& State, int32 Offer, FRandomStream& Random)
{
	if (!State.Offers.IsValidIndex(Offer) || State.Offers[Offer].bSold)
	{
		return FString();
	}
	FMerchantOffer& Item = State.Offers[Offer];
	if (State.Coins < Item.Price)
	{
		return FString::Printf(TEXT("Не хватает монет: нужно %d"), Item.Price);
	}

	FString Result;
	if (Item.Goods == EMerchantGoods::Plant)
	{
		if (!HasFreePot(State))
		{
			return TEXT("Для растения нужен свободный горшок");
		}
		for (FGardenPlant& Slot : State.Pots)
		{
			if (!Slot.bOccupied)
			{
				Slot = Item.Plant;
				break;
			}
		}
		Result = FString::Printf(TEXT("Новый боец в каюте: %s"), *Name(Item.Plant));
	}
	else
	{
		FGardenSeed Seed = Item.Seed;
		if (Item.Goods == EMerchantGoods::Contraband)
		{
			Seed.MinRarity = RollRarity(Random, false, 0);
		}
		if (!AddSeed(State, Seed))
		{
			return TEXT("Мешочек семян полон");
		}
		Result = FString::Printf(TEXT("%s семечко ваше!"), RarityName(Seed.MinRarity));
	}
	State.Coins -= Item.Price;
	Item.bSold = true;
	return Result;
}

FString MerchantName(const FGardenState& State)
{
	return MerchantNames[FMath::Clamp(State.Merchant, 0, MerchantCount - 1)];
}

void AfterBattle(FGardenPlant& Plant, bool bSurvived)
{
	Plant.Energy = Percent(Plant.Energy - FightEnergy);
	Plant.Water = Percent(Plant.Water - 10.f);
	// A battle wounds but never kills.
	Plant.Vitality = FMath::Max(FMath::Min(Plant.Vitality, 5.f), Plant.Vitality - (bSurvived ? 5.f : 20.f));
	Plant.bNeedsCare = true;
}

FString Release(FGardenState& State, int32 Pot)
{
	const FGardenPlant* Plant = Find(State, Pot);
	if (!Plant)
	{
		return FString();
	}
	const FString PlantName = Name(*Plant);
	MoveToHerbarium(State, Pot);
	return FString::Printf(TEXT("%s: теперь в гербарии"), *PlantName);
}

FString WatchAd(FGardenState& State, int32 Entry)
{
	if (!State.Herbarium.IsValidIndex(Entry) || State.Herbarium[Entry].bSeedTaken || !HasFreePot(State))
	{
		return TEXT("Нужен свободный горшок");
	}
	FHerbariumEntry& Item = State.Herbarium[Entry];
	const int32 Needed = AdsToRevive(Item.Plant);
	++Item.AdsWatched;
	if (Item.AdsWatched < Needed)
	{
		return FString::Printf(TEXT("%s: подаёт признаки жизни (%d из %d)"), *Name(Item.Plant), Item.AdsWatched, Needed);
	}

	FGardenPlant Plant = Item.Plant;
	Plant.Water = 60.f;
	Plant.Vitality = 40.f;
	Plant.Energy = 30.f;
	Plant.bAphids = false;
	Plant.bNeedsCare = false;
	State.Herbarium.RemoveAt(Entry);
	for (FGardenPlant& Slot : State.Pots)
	{
		if (!Slot.bOccupied)
		{
			Slot = Plant;
			break;
		}
	}
	return FString::Printf(TEXT("%s: снова с нами!"), *Name(Plant));
}

FString TakeSeed(FGardenState& State, int32 Entry, FRandomStream& Random)
{
	if (!State.Herbarium.IsValidIndex(Entry) || State.Herbarium[Entry].bSeedTaken)
	{
		return FString();
	}
	if (State.Seeds.Num() >= SeedLimit)
	{
		return TEXT("Мешочек семян полон");
	}
	FHerbariumEntry& Item = State.Herbarium[Entry];
	FGardenSeed Seed;
	if (Item.Plant.Abilities.Num() > 0)
	{
		Seed.InheritedAbility = Item.Plant.Abilities[Random.RandRange(0, Item.Plant.Abilities.Num() - 1)];
	}
	State.Seeds.Add(Seed);
	Item.bSeedTaken = true;
	return FString::Printf(TEXT("%s: осталось семечко с памятью о нём"), *Name(Item.Plant));
}

bool CanFight(const FGardenPlant& Plant)
{
	return Plant.bOccupied && !Plant.bNeedsCare && Plant.Energy >= FightEnergy;
}

bool HasFreePot(const FGardenState& State)
{
	for (const FGardenPlant& Plant : State.Pots)
	{
		if (!Plant.bOccupied)
		{
			return true;
		}
	}
	return false;
}

int32 AdsToRevive(const FGardenPlant& Plant)
{
	return Plant.Rarity >= EPlantRarity::Legendary ? 3 : Plant.Rarity == EPlantRarity::Epic ? 2 : 1;
}

float Power(const FGardenPlant& Plant)
{
	return RarityPower[static_cast<int32>(Plant.Rarity)] * Traits[Plant.Trait].Power
		* (0.4f + 0.006f * Plant.Growth)
		* (0.4f + 0.006f * Plant.Vitality)
		* (0.5f + 0.005f * Plant.Energy);
}

const TCHAR* RarityName(EPlantRarity Rarity)
{
	return RarityNames[static_cast<int32>(Rarity)];
}

FString Name(const FGardenPlant& Plant)
{
	return PlantCatalog::Species(Plant.Species).Name;
}

FString Describe(const FGardenPlant& Plant)
{
	FString Text = FString::Printf(TEXT("%s, %s, стихия: %s"), RarityName(Plant.Rarity), Traits[Plant.Trait].Name,
		PlantCatalog::ElementName(PlantCatalog::Species(Plant.Species).Element));
	for (const int32 Ability : Plant.Abilities)
	{
		const FAbilityInfo& Info = PlantCatalog::Ability(Ability);
		Text += FString::Printf(TEXT("\n- %s: %s"), Info.Name, Info.Description);
	}
	return Text;
}

FString Status(const FGardenPlant& Plant)
{
	if (Plant.Water <= 0.f) return TEXT("Засыхает! Срочно полить");
	if (Plant.bNeedsCare) return TEXT("Ранено после боя, нужна забота");
	if (Plant.bAphids) return TEXT("На листьях тля");
	if (Plant.Vitality < 50.f) return TEXT("Вянет");
	if (Plant.Water <= ComfortWater) return TEXT("Хочет пить");
	if (Plant.Energy < FightEnergy) return TEXT("Устало, отдыхает");
	if (Plant.Growth < 25.f) return TEXT("Росток: в бою пока слабоват");
	return TEXT("Довольно, готово к бою");
}
}
