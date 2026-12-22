#include "GardenRules.h"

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
	constexpr int32 SeedLimit = 9;
	constexpr float PollinationGrowth = 8.f;
	constexpr float FightEnergy = 50.f;
	constexpr float FightGrowth = 25.f;

	const TCHAR* const SpeciesNames[] = {
		TEXT("Шипохвост"), TEXT("Лунный мак"), TEXT("Громовая репа"), TEXT("Кактус-боксёр"),
		TEXT("Сонный папоротник"), TEXT("Медовая роза"), TEXT("Ледяной чеснок"), TEXT("Огнецвет"),
		TEXT("Болотная лилия"), TEXT("Хищный тюльпан"), TEXT("Каменный мох"), TEXT("Звёздный лотос")
	};

	// Names only for now: effects arrive together with the battle.
	const TCHAR* const AbilityNames[] = {
		TEXT("Колючая броня"), TEXT("Ядовитая пыльца"), TEXT("Залп семенами"), TEXT("Глубокие корни"),
		TEXT("Вампирский сок"), TEXT("Ослепляющий цвет"), TEXT("Лечащий нектар"), TEXT("Хлёсткая лоза"),
		TEXT("Морозный лист"), TEXT("Искра"), TEXT("Каменная кора"), TEXT("Споры сна"),
		TEXT("Двойной бутон"), TEXT("Болотный шаг"), TEXT("Солнечный удар"), TEXT("Лунное сияние"),
		TEXT("Липкая смола"), TEXT("Зов пчёл"), TEXT("Взрывной плод"), TEXT("Второе дыхание"),
		TEXT("Тень кроны"), TEXT("Цепкие усики"), TEXT("Едкая роса"), TEXT("Последний лепесток")
	};

	const TCHAR* const RarityNames[] = { TEXT("Обычное"), TEXT("Редкое"), TEXT("Эпическое"), TEXT("Легендарное") };
	const float RarityPower[] = { 100.f, 130.f, 170.f, 230.f };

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

	constexpr int32 SpeciesCount = sizeof(SpeciesNames) / sizeof(SpeciesNames[0]);
	constexpr int32 AbilityCount = sizeof(AbilityNames) / sizeof(AbilityNames[0]);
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
		Plant.Species = FMath::Clamp(Plant.Species, 0, SpeciesCount - 1);
		Plant.Trait = FMath::Clamp(Plant.Trait, 0, TraitCount - 1);
		for (int32& Ability : Plant.Abilities)
		{
			Ability = FMath::Clamp(Ability, 0, AbilityCount - 1);
		}
	}

	FGardenPlant Generate(const FGardenSeed& Seed, FRandomStream& Random)
	{
		FGardenPlant Plant;
		Plant.bOccupied = true;
		Plant.Species = Random.RandRange(0, SpeciesCount - 1);
		Plant.Trait = Random.RandRange(0, TraitCount - 1);

		const float Roll = Random.FRand();
		Plant.Rarity = Roll < 0.02f ? EPlantRarity::Legendary
			: Roll < 0.11f ? EPlantRarity::Epic
			: Roll < 0.35f ? EPlantRarity::Rare
			: EPlantRarity::Common;

		if (Seed.InheritedAbility != INDEX_NONE)
		{
			Plant.Abilities.Add(FMath::Clamp(Seed.InheritedAbility, 0, AbilityCount - 1));
		}
		const int32 Wanted = Plant.Rarity >= EPlantRarity::Epic ? 3 : 2;
		while (Plant.Abilities.Num() < Wanted)
		{
			Plant.Abilities.AddUnique(Random.RandRange(0, AbilityCount - 1));
		}
		return Plant;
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
}

void Advance(FGardenState& State, double Seconds, FRandomStream& Random)
{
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
	return FString::Printf(TEXT("Проросло: %s! %s"), *Name(State.Pots[Pot]), RarityNames[static_cast<int32>(State.Pots[Pot].Rarity)]);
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

FString Fight(FGardenState& State, int32 Pot, FRandomStream& Random)
{
	FGardenPlant* Plant = Find(State, Pot);
	if (!Plant || !CanFight(*Plant))
	{
		return TEXT("Растение не готово к бою");
	}

	// Placeholder until the tactical battle exists.
	const float Strength = Power(*Plant);
	const float Enemy = Random.FRandRange(40.f, 160.f);
	const bool bWon = Random.FRand() < Strength / (Strength + Enemy);

	Plant->Energy = Percent(Plant->Energy - FightEnergy);
	Plant->Water = Percent(Plant->Water - 20.f);
	// A fight wounds but never kills.
	Plant->Vitality = FMath::Max(FMath::Min(Plant->Vitality, 5.f), Plant->Vitality - (bWon ? 5.f : 15.f));
	Plant->bNeedsCare = true;

	if (!bWon)
	{
		return FString::Printf(TEXT("%s: поражение. Растению нужна забота"), *Name(*Plant));
	}
	if (State.Seeds.Num() >= SeedLimit)
	{
		return FString::Printf(TEXT("%s: победа! Но мешочек семян полон"), *Name(*Plant));
	}
	State.Seeds.Add(FGardenSeed());
	return FString::Printf(TEXT("%s: победа! Найдено семечко"), *Name(*Plant));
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
	return Plant.bOccupied && !Plant.bNeedsCare && Plant.Energy >= FightEnergy && Plant.Growth >= FightGrowth;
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
	return Plant.Rarity == EPlantRarity::Legendary ? 3 : Plant.Rarity == EPlantRarity::Epic ? 2 : 1;
}

float Power(const FGardenPlant& Plant)
{
	return RarityPower[static_cast<int32>(Plant.Rarity)] * Traits[Plant.Trait].Power
		* (0.4f + 0.006f * Plant.Growth)
		* (0.4f + 0.006f * Plant.Vitality)
		* (0.5f + 0.005f * Plant.Energy);
}

FString Name(const FGardenPlant& Plant)
{
	return SpeciesNames[Plant.Species];
}

FString Describe(const FGardenPlant& Plant)
{
	FString Text = FString::Printf(TEXT("%s, %s"), RarityNames[static_cast<int32>(Plant.Rarity)], Traits[Plant.Trait].Name);
	for (const int32 Ability : Plant.Abilities)
	{
		Text += TEXT("\n- ");
		Text += AbilityNames[Ability];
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
	if (Plant.Growth < FightGrowth) return TEXT("Ещё росток");
	return TEXT("Довольно, готово к бою");
}
}
