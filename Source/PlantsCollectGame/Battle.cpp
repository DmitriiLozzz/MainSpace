#include "Battle.h"

#include "GardenRules.h"

namespace
{
	constexpr float EnemyStepSeconds = 0.45f;
	constexpr int32 DroughtTurn = 12;
	constexpr int32 MaxMinions = 3;

	const FAbilityInfo BasicAttack = { .Name = TEXT("Атака"), .Description = TEXT(""), .Target = EAbilityTarget::Enemy, .Damage = 1.f };

	int32 ScaleInt(float Value, float Multiplier)
	{
		return FMath::Max(1, FMath::RoundToInt32(Value * Multiplier));
	}

	const FAbilityInfo& SlotInfo(const FBattleUnit& Unit, int32 Slot)
	{
		return Unit.Abilities.IsValidIndex(Slot) ? PlantCatalog::Ability(Unit.Abilities[Slot].Id) : BasicAttack;
	}

	int32 BiomeOf(int32 Stage)
	{
		return (Stage * 5 + Stage / 3) % 4;
	}
}

bool FBattleUnit::Has(int32 AbilityId) const
{
	for (const FBattleAbility& Ability : Abilities)
	{
		if (Ability.Id == AbilityId)
		{
			return true;
		}
	}
	return false;
}

const TCHAR* FBattle::BiomeName(int32 InStage)
{
	const TCHAR* const Names[] = { TEXT("Болотная луна"), TEXT("Солнечная станция"), TEXT("Тёмная туманность"), TEXT("Астероид") };
	return Names[BiomeOf(InStage)];
}

const TCHAR* FBattle::TileName(EBattleTile Tile)
{
	switch (Tile)
	{
	case EBattleTile::Rock: return TEXT("Камень");
	case EBattleTile::Swamp: return TEXT("Болото");
	case EBattleTile::Sun: return TEXT("Солнце");
	case EBattleTile::Shade: return TEXT("Тень");
	case EBattleTile::Thorns: return TEXT("ШИПЫ");
	case EBattleTile::Spores: return TEXT("СПОРЫ");
	case EBattleTile::Bomb: return TEXT("ГРИБ-БОМБА");
	case EBattleTile::Seed: return TEXT("СЕМЕЧКО");
	case EBattleTile::Portal: return TEXT("ПОРТАЛ");
	case EBattleTile::Wormhole: return TEXT("ЧЕРВОТОЧИНА");
	default: return TEXT("");
	}
}

EArenaShape FBattle::ShapeOf(int32 InStage)
{
	using EShape = EArenaShape;
	// Bosses on stages 3, 6 and 9 get a different shape each.
	const EShape Shapes[] = { EShape::Box, EShape::Tube, EShape::Pit, EShape::Tube, EShape::Pit, EShape::Box, EShape::Pit, EShape::Box, EShape::Tube };
	return Shapes[(FMath::Max(1, InStage) - 1) % 9];
}

void FBattle::Focus(int32 Unit)
{
	FocusUnit = Unit;
	++FocusSerial;
}

TArray<int32> FBattle::CellsAround(int32 Center) const
{
	TArray<int32> Result;
	for (int32 Ring = 0; Ring <= Arena.Num() && Result.Num() < Arena.Num(); ++Ring)
	{
		for (int32 Cell = 0; Cell < Arena.Num(); ++Cell)
		{
			if (Distance(Center, Cell) == Ring)
			{
				Result.Add(Cell);
			}
		}
	}
	return Result;
}

void FBattle::Start(const FGardenState& State, const TArray<int32>& Squad, int32 Seed)
{
	Random.Initialize(Seed);
	Stage = FMath::Max(1, State.Stage);
	Pity = State.Pity;
	Arena.Build(ShapeOf(Stage));

	// Squads start a few steps apart, on the same tier of a pit.
	constexpr int32 StartDistance = 5;
	int32 PlayerCenter = INDEX_NONE;
	int32 EnemyCenter = INDEX_NONE;
	while (EnemyCenter == INDEX_NONE)
	{
		PlayerCenter = Random.RandRange(0, Arena.Num() - 1);
		const int32 Candidate = Random.RandRange(0, Arena.Num() - 1);
		if (Arena.Cells[PlayerCenter].Height == Arena.Cells[Candidate].Height && Distance(PlayerCenter, Candidate) == StartDistance)
		{
			EnemyCenter = Candidate;
		}
	}
	const TArray<int32> PlayerCells = CellsAround(PlayerCenter);
	const TArray<int32> EnemyCells = CellsAround(EnemyCenter);
	TArray<int32> Reserved;
	for (int32 Index = 0; Index < 5; ++Index)
	{
		Reserved.Add(PlayerCells[Index]);
		Reserved.Add(EnemyCells[Index]);
	}
	BuildBoard(Reserved);

	for (const int32 Pot : Squad)
	{
		if (Units.Num() >= SquadLimit || !State.Pots.IsValidIndex(Pot) || !GardenRules::CanFight(State.Pots[Pot]))
		{
			continue;
		}
		const FGardenPlant& Plant = State.Pots[Pot];
		const FSpeciesInfo& Species = PlantCatalog::Species(Plant.Species);
		const float Strength = 0.6f + 0.4f * GardenRules::Power(Plant) / 100.f;

		FBattleUnit Unit;
		Unit.Name = Species.Name;
		Unit.Pot = Pot;
		Unit.Species = Plant.Species;
		Unit.bPlayer = true;
		Unit.Element = Species.Element;
		Unit.Rarity = Plant.Rarity;
		Unit.MaxHealth = ScaleInt(static_cast<float>(Species.Health), Strength);
		Unit.Health = Unit.MaxHealth;
		Unit.Attack = ScaleInt(static_cast<float>(Species.Attack), Strength);
		Unit.Range = Species.Range;
		for (const int32 Id : Plant.Abilities)
		{
			FBattleAbility Ability;
			Ability.Id = Id;
			Unit.Abilities.Add(Ability);
		}
		Unit.Move = Species.Move + (Unit.Has(PlantAbility::BogStep) ? 1 : 0);
		Unit.Cell = PlayerCells[Units.Num()];
		Units.Add(Unit);
	}

	if (IsBossStage(Stage))
	{
		const EBossKind Kinds[] = { EBossKind::RottenPumpkin, EBossKind::WeedKing, EBossKind::HungryMaw };
		AddEnemy(EnemyCells[0], Kinds[(Stage / 3 - 1) % 3]);
		AddEnemy(EnemyCells[1], EBossKind::None);
		Say(FString::Printf(TEXT("Чемпион арены: %s! Пираты ревут"), *Units[Units.Num() - 2].Name));
	}
	else
	{
		const int32 Count = FMath::Min(4, 2 + Stage / 4);
		for (int32 Index = 0; Index < Count; ++Index)
		{
			AddEnemy(EnemyCells[Index], EBossKind::None);
		}
		Say(FString::Printf(TEXT("%s. Ваш ход"), BiomeName(Stage)));
	}
	StartTeamTurn(true);
	SelectStrongest();
}

void FBattle::SelectStrongest()
{
	if (Phase != EBattlePhase::Player)
	{
		return;
	}
	int32 Best = INDEX_NONE;
	int32 BestStrength = 0;
	for (int32 Index = 0; Index < Units.Num(); ++Index)
	{
		const FBattleUnit& Unit = Units[Index];
		// Sleeping plants are chosen only if nobody else is left.
		const int32 Strength = Unit.Attack * Unit.MaxHealth * (Unit.bActed ? 1 : 100);
		if (Unit.bPlayer && Unit.IsAlive() && Strength > BestStrength)
		{
			Best = Index;
			BestStrength = Strength;
		}
	}
	Selected = Best;
	SelectedAbility = INDEX_NONE;
	Focus(Best);
}

void FBattle::BuildBoard(const TArray<int32>& Reserved)
{
	// Swamp, sun, shade, rock counts per biome. Traps are the same everywhere.
	const int32 Terrain[4][4] = { { 7, 1, 1, 2 }, { 1, 7, 1, 2 }, { 1, 1, 7, 2 }, { 1, 2, 2, 5 } };
	const int32* Counts = Terrain[BiomeOf(Stage)];

	do
	{
		Cells.SetNum(0);
		Cells.SetNum(Arena.Num());
		const auto Place = [this, &Reserved](EBattleTile Tile, int32 Amount)
		{
			while (Amount > 0)
			{
				const int32 Cell = Random.RandRange(0, Arena.Num() - 1);
				if (Cells[Cell].Tile == EBattleTile::Ground && !Reserved.Contains(Cell))
				{
					Cells[Cell].Tile = Tile;
					--Amount;
				}
			}
		};
		Place(EBattleTile::Rock, Counts[3]);
		Place(EBattleTile::Seed, Random.FRand() < 0.3f ? 2 : 1);
		Place(EBattleTile::Portal, 2);
		Place(EBattleTile::Wormhole, 1);
		Place(EBattleTile::Bomb, 2);
		Place(EBattleTile::Thorns, 2);
		Place(EBattleTile::Spores, 1);
		if (Arena.Shape == EArenaShape::Box)
		{
			// Every face has its own landscape.
			const EBattleTile Themes[] = { EBattleTile::Swamp, EBattleTile::Sun, EBattleTile::Shade };
			const int32 Offset = Random.RandRange(0, 2);
			for (int32 Cell = 0; Cell < Arena.Num(); ++Cell)
			{
				if (Cells[Cell].Tile == EBattleTile::Ground && Random.FRand() < 0.5f)
				{
					Cells[Cell].Tile = Themes[(Arena.Cells[Cell].Face + Offset) % 3];
				}
			}
		}
		else
		{
			Place(EBattleTile::Swamp, Counts[0]);
			Place(EBattleTile::Sun, Counts[1]);
			Place(EBattleTile::Shade, Counts[2]);
		}
	}
	while (!IsConnected() || !ArePortalsFar());
}

bool FBattle::ArePortalsFar() const
{
	// A jump between neighbouring cells would look like an ordinary step.
	constexpr int32 MinDistance = 5;
	for (int32 A = 0; A < Cells.Num(); ++A)
	{
		for (int32 B = 0; B < A; ++B)
		{
			if (Cells[A].Tile == EBattleTile::Portal && Cells[B].Tile == EBattleTile::Portal)
			{
				return Distance(A, B) >= MinDistance;
			}
		}
	}
	return false;
}

bool FBattle::IsConnected() const
{
	TArray<int32> Visited;
	for (int32 Cell = 0; Cell < Cells.Num() && Visited.Num() == 0; ++Cell)
	{
		if (Cells[Cell].Tile != EBattleTile::Rock)
		{
			Visited.Add(Cell);
		}
	}
	for (int32 Index = 0; Index < Visited.Num(); ++Index)
	{
		const int32 Current = Visited[Index];
		for (const int32 Next : Arena.Cells[Current].Next)
		{
			if (Next != INDEX_NONE && Cells[Next].Tile != EBattleTile::Rock)
			{
				Visited.AddUnique(Next);
			}
		}
	}
	int32 Open = 0;
	for (const FBattleCell& Cell : Cells)
	{
		Open += Cell.Tile != EBattleTile::Rock ? 1 : 0;
	}
	return Visited.Num() == Open;
}

void FBattle::AddEnemy(int32 Cell, EBossKind Boss)
{
	const int32 SpeciesIndex = Random.RandRange(0, PlantCatalog::CommonSpeciesCount - 1);
	const FSpeciesInfo& Species = PlantCatalog::Species(SpeciesIndex);
	const float Strength = 0.62f + 0.05f * Stage;

	FBattleUnit Unit;
	Unit.Name = FString::Printf(TEXT("Дикий %s"), Species.Name);
	Unit.Cell = Cell;
	Unit.Boss = Boss;
	Unit.Species = SpeciesIndex;
	Unit.Element = Species.Element;
	Unit.MaxHealth = ScaleInt(static_cast<float>(Species.Health), Strength);
	Unit.Attack = ScaleInt(static_cast<float>(Species.Attack), Strength);
	Unit.Range = Species.Range;
	Unit.Move = Species.Move;

	const int32 AbilityCount = Stage < 3 ? 1 : 2;
	TArray<int32> Ids;
	while (Ids.Num() < AbilityCount)
	{
		Ids.AddUnique(Random.RandRange(0, PlantCatalog::CommonAbilityCount - 1));
	}
	if (Boss != EBossKind::None)
	{
		Unit.Name = Boss == EBossKind::WeedKing ? TEXT("Король сорняков")
			: Boss == EBossKind::RottenPumpkin ? TEXT("Гнилая тыква")
			: TEXT("Голодная пасть");
		Unit.MaxHealth = ScaleInt(170.f, Strength);
		Unit.Attack = ScaleInt(18.f, Strength);
		Unit.Range = Boss == EBossKind::RottenPumpkin ? 2 : 1;
		Unit.Move = 2;
		Unit.Rarity = EPlantRarity::Legendary;
		Ids.SetNum(0);
		Ids.Add(Boss == EBossKind::HungryMaw ? 4 : Boss == EBossKind::WeedKing ? 7 : 22);
	}
	for (const int32 Id : Ids)
	{
		FBattleAbility Ability;
		Ability.Id = Id;
		Unit.Abilities.Add(Ability);
	}
	if (Unit.Has(PlantAbility::BogStep))
	{
		++Unit.Move;
	}
	Unit.Health = Unit.MaxHealth;
	Units.Add(Unit);
}

int32 FBattle::UnitAt(int32 Cell) const
{
	for (int32 Index = 0; Index < Units.Num(); ++Index)
	{
		if (Units[Index].IsAlive() && Units[Index].Cell == Cell)
		{
			return Index;
		}
	}
	return INDEX_NONE;
}

bool FBattle::IsTrap(int32 Cell) const
{
	const EBattleTile Tile = Cells[Cell].Tile;
	return Tile == EBattleTile::Thorns || Tile == EBattleTile::Spores || Tile == EBattleTile::Bomb;
}

bool FBattle::StopsWalking(int32 Cell) const
{
	const EBattleTile Tile = Cells[Cell].Tile;
	return Tile == EBattleTile::Portal || Tile == EBattleTile::Wormhole;
}

int32 FBattle::Landing(int32 Unit, int32 Cell) const
{
	const FBattleUnit& Mover = Units[Unit];
	int32 Exit = Cell;
	if (Cells[Cell].Tile == EBattleTile::Portal && Cells[Mover.Cell].Tile == EBattleTile::Portal && Mover.Cell != Cell)
	{
		// Already used the portal by moving from one end to the other.
		return Cell;
	}
	if (Cells[Cell].Tile == EBattleTile::Portal)
	{
		for (int32 Other = 0; Other < Arena.Num(); ++Other)
		{
			if (Other != Cell && Cells[Other].Tile == EBattleTile::Portal)
			{
				Exit = Other;
			}
		}
	}
	else if (Cells[Cell].Tile == EBattleTile::Wormhole && Mover.Boss == EBossKind::None && Mover.History.Num() > 0)
	{
		Exit = Mover.History[FMath::Max(0, Mover.History.Num() - 3)].Cell;
	}
	const int32 Occupant = UnitAt(Exit);
	return Occupant == INDEX_NONE || Occupant == Unit ? Exit : Cell;
}

int32 FBattle::CountEnemies() const
{
	int32 Count = 0;
	for (const FBattleUnit& Unit : Units)
	{
		Count += !Unit.bPlayer && Unit.IsAlive() ? 1 : 0;
	}
	return Count;
}

void FBattle::Cheer(int32 Amount, const TCHAR* Reason)
{
	Coins += Amount;
	Say(FString::Printf(TEXT("Публика: %s! +%d монет"), Reason, Amount));
}

int32 FBattle::StepCost(const FBattleUnit& Unit, int32 From, int32 To) const
{
	const bool bSlow = Cells[To].Tile == EBattleTile::Swamp && Unit.Element != EPlantElement::Water && !Unit.Has(PlantAbility::BogStep);
	const bool bClimb = Arena.Cells[To].Height > Arena.Cells[From].Height;
	return bSlow || bClimb ? 2 : 1;
}

TArray<int32> FBattle::WalkPath(int32 Unit, int32 Cell) const
{
	const FBattleUnit& Mover = Units[Unit];
	const TArray<int32> Cost = Reach(Unit);
	TArray<int32> Backwards;
	int32 Current = Cell;
	while (Current != Mover.Cell && Current != INDEX_NONE)
	{
		Backwards.Add(Current);
		int32 Previous = INDEX_NONE;
		for (const int32 Next : Arena.Cells[Current].Next)
		{
			const bool bPassable = Next != INDEX_NONE && Cost[Next] >= 0
				&& (Next == Mover.Cell || !(StopsWalking(Next) || (IsTrap(Next) && !Mover.Has(PlantAbility::BogStep))));
			if (bPassable && Cost[Next] + StepCost(Mover, Next, Current) == Cost[Current])
			{
				Previous = Next;
			}
		}
		Current = Previous;
	}
	TArray<int32> Path;
	for (int32 Index = Backwards.Num() - 1; Index >= 0; --Index)
	{
		Path.Add(Backwards[Index]);
	}
	return Path;
}

TArray<int32> FBattle::Reach(int32 Unit) const
{
	TArray<int32> Cost;
	for (int32 Cell = 0; Cell < Arena.Num(); ++Cell)
	{
		Cost.Add(INDEX_NONE);
	}
	const FBattleUnit& Mover = Units[Unit];
	Cost[Mover.Cell] = 0;
	if (Mover.bMoved)
	{
		return Cost;
	}

	const bool bBogStep = Mover.Has(PlantAbility::BogStep);
	if (Cells[Mover.Cell].Tile == EBattleTile::Portal)
	{
		// Standing on a portal, a unit can jump back through it.
		for (int32 Cell = 0; Cell < Arena.Num(); ++Cell)
		{
			if (Cell != Mover.Cell && Cells[Cell].Tile == EBattleTile::Portal && UnitAt(Cell) == INDEX_NONE)
			{
				Cost[Cell] = 1;
			}
		}
	}
	bool bChanged = true;
	while (bChanged)
	{
		bChanged = false;
		for (int32 Cell = 0; Cell < Arena.Num(); ++Cell)
		{
			// A trap can be a destination, but nobody walks through it by accident.
			if (Cost[Cell] < 0 || (Cell != Mover.Cell && (StopsWalking(Cell) || (IsTrap(Cell) && !bBogStep))))
			{
				continue;
			}
			for (const int32 Next : Arena.Cells[Cell].Next)
			{
				if (Next == INDEX_NONE || Cells[Next].Tile == EBattleTile::Rock || UnitAt(Next) != INDEX_NONE)
				{
					continue;
				}
				const int32 Total = Cost[Cell] + StepCost(Mover, Cell, Next);
				if (Total <= Mover.Move && (Cost[Next] < 0 || Total < Cost[Next]))
				{
					Cost[Next] = Total;
					bChanged = true;
				}
			}
		}
	}
	return Cost;
}

float FBattle::TerrainFactor(const FBattleUnit& Unit, int32 Cell) const
{
	constexpr float Home = 1.3f;
	constexpr float Hostile = 0.75f;
	const EBattleTile Tile = Cells[Cell].Tile;
	switch (Unit.Element)
	{
	case EPlantElement::Water:
		return Tile == EBattleTile::Swamp ? Home : Tile == EBattleTile::Sun ? Hostile : 1.f;
	case EPlantElement::Sun:
		return Tile == EBattleTile::Sun ? Home : Tile == EBattleTile::Shade ? Hostile : 1.f;
	case EPlantElement::Shade:
		return Tile == EBattleTile::Shade ? Home : Tile == EBattleTile::Sun ? Hostile : 1.f;
	default:
		break;
	}
	if (Tile == EBattleTile::Swamp)
	{
		return Hostile;
	}
	for (const int32 Next : Arena.Cells[Cell].Next)
	{
		if (Next != INDEX_NONE && Cells[Next].Tile == EBattleTile::Rock)
		{
			return Home;
		}
	}
	return 1.f;
}

float FBattle::DamageMultiplier(const FBattleUnit& Unit, int32 From, int32 Slot) const
{
	float Result = SlotInfo(Unit, Slot).Damage * TerrainFactor(Unit, From);
	if (Unit.Abilities.IsValidIndex(Slot) && Unit.Abilities[Slot].Id == PlantAbility::SunStrike && Cells[From].Tile == EBattleTile::Sun)
	{
		Result *= 1.5f;
	}
	return Result;
}

int32 FBattle::PreviewDamage(int32 Unit, int32 From, int32 Slot, int32 Target) const
{
	const FBattleUnit& Source = Units[Unit];
	float Amount = Source.Attack * DamageMultiplier(Source, From, Slot);
	if (!Source.Abilities.IsValidIndex(Slot) && Source.Has(PlantAbility::TwinBud))
	{
		Amount *= 1.3f;
	}
	if (Units[Target].Has(PlantAbility::StoneBark))
	{
		Amount *= 0.75f;
	}
	return FMath::RoundToInt32(Amount);
}

bool FBattle::IsValidTarget(int32 Unit, int32 From, int32 Slot, int32 Cell) const
{
	const FBattleUnit& Source = Units[Unit];
	if (Source.bActed)
	{
		return false;
	}
	const FAbilityInfo& Info = SlotInfo(Source, Slot);
	const bool bBasic = !Source.Abilities.IsValidIndex(Slot);
	if (Info.Target == EAbilityTarget::Passive || (!bBasic && Source.Abilities[Slot].Cooldown > 0))
	{
		return false;
	}
	if (Distance(From, Cell) > (bBasic ? Source.Range : Info.Range) + HeightBonus(From, Cell))
	{
		return false;
	}

	// From may be a cell the unit has not moved to yet.
	int32 Occupant = UnitAt(Cell);
	if (Cell == From)
	{
		Occupant = Unit;
	}
	else if (Occupant == Unit)
	{
		Occupant = INDEX_NONE;
	}

	if (Info.Target == EAbilityTarget::Ally)
	{
		return Occupant != INDEX_NONE && Units[Occupant].bPlayer == Source.bPlayer && !(Info.bRefresh && Occupant == Unit);
	}
	return Occupant == INDEX_NONE
		? Cells[Cell].Tile == EBattleTile::Bomb
		: Units[Occupant].bPlayer != Source.bPlayer;
}

void FBattle::Popup(int32 Cell, const FString& Text)
{
	Emit(EBattleEvent::Text, INDEX_NONE, Cell, 0, Text);
}

void FBattle::Emit(EBattleEvent Kind, int32 Unit, int32 Cell, int32 Amount, const FString& Text)
{
	FBattleEvent Event;
	Event.Kind = Kind;
	Event.Unit = Unit;
	Event.Cell = Cell;
	Event.Amount = Amount;
	Event.Text = Text;
	Events.Add(Event);
}

void FBattle::SetTile(int32 Cell, EBattleTile Tile)
{
	Cells[Cell].Tile = Tile;
	Emit(EBattleEvent::Tile, INDEX_NONE, Cell, static_cast<int32>(Tile));
}

void FBattle::Say(const FString& Text)
{
	Log.Add(Text);
	if (Log.Num() > 5)
	{
		Log.RemoveAt(0);
	}
}

void FBattle::HealUnit(int32 Unit, int32 Amount)
{
	FBattleUnit& Target = Units[Unit];
	const int32 Healed = FMath::Min(Amount, Target.MaxHealth - Target.Health);
	if (Target.IsAlive() && Healed > 0)
	{
		Target.Health += Healed;
		Emit(EBattleEvent::Health, Unit, Target.Cell, Target.Health, FString::Printf(TEXT("+%d"), Healed));
	}
}

int32 FBattle::Hurt(int32 Target, int32 Amount, int32 Attacker)
{
	FBattleUnit& Victim = Units[Target];
	if (!Victim.IsAlive() || Amount <= 0)
	{
		return 0;
	}
	if (Victim.Has(PlantAbility::StoneBark))
	{
		Amount = ScaleInt(static_cast<float>(Amount), 0.75f);
	}
	const int32 Absorbed = FMath::Min(Victim.Shield, Amount);
	Victim.Shield -= Absorbed;
	const int32 Dealt = FMath::Min(Victim.Health, Amount - Absorbed);
	Victim.Health -= Dealt;
	Emit(EBattleEvent::Health, Target, Victim.Cell, Victim.Health, Dealt > 0 ? FString::Printf(TEXT("-%d"), Dealt) : FString(TEXT("щит")));

	if (Victim.Health <= 0)
	{
		if (Victim.Has(PlantAbility::SecondWind) && !Victim.bSecondWindUsed)
		{
			Victim.bSecondWindUsed = true;
			Victim.Health = 1;
			Emit(EBattleEvent::Health, Target, Victim.Cell, 1, TEXT("жив!"));
			Say(FString::Printf(TEXT("%s: второе дыхание!"), *Victim.Name));
		}
		else
		{
			Say(FString::Printf(TEXT("%s повержен(а)"), *Victim.Name));
			if (!Victim.bPlayer)
			{
				if (Attacker == INDEX_NONE)
				{
					Cheer(8, TEXT("арена добила"));
				}
				else
				{
					Coins += 3;
				}
			}
			if (Victim.Has(PlantAbility::LastPetal))
			{
				for (int32 Index = 0; Index < Units.Num(); ++Index)
				{
					if (Units[Index].bPlayer != Victim.bPlayer && AreaDistance(Units[Index].Cell, Victim.Cell) <= 1)
					{
						Hurt(Index, Victim.Attack * 2, INDEX_NONE);
					}
				}
			}
		}
	}

	if (Victim.Boss != EBossKind::None && Victim.IsAlive() && !Victim.bEnraged && Victim.Health * 2 <= Victim.MaxHealth)
	{
		Victim.bEnraged = true;
		Victim.Attack = ScaleInt(static_cast<float>(Victim.Attack), 1.3f);
		Say(FString::Printf(TEXT("%s в ярости!"), *Victim.Name));
	}
	if (Attacker != INDEX_NONE && Victim.Has(PlantAbility::ThornArmor) && Distance(Units[Attacker].Cell, Victim.Cell) <= 1)
	{
		Hurt(Attacker, ScaleInt(static_cast<float>(Amount), 0.3f), INDEX_NONE);
	}
	return Dealt;
}

void FBattle::Explode(int32 Cell)
{
	if (Cells[Cell].Tile == EBattleTile::Bomb)
	{
		SetTile(Cell, EBattleTile::Ground);
	}
	Emit(EBattleEvent::Blast, INDEX_NONE, Cell, 0, TEXT("БУМ!"));
	const int32 Amount = 20 + 2 * Stage;
	for (int32 Index = 0; Index < Units.Num(); ++Index)
	{
		if (AreaDistance(Units[Index].Cell, Cell) <= 1)
		{
			Hurt(Index, Amount, INDEX_NONE);
		}
	}
	for (int32 Other = 0; Other < Arena.Num(); ++Other)
	{
		if (Cells[Other].Tile == EBattleTile::Bomb && AreaDistance(Other, Cell) <= 1)
		{
			Explode(Other);
		}
	}
}

void FBattle::EnterCell(int32 Unit)
{
	FBattleUnit& Mover = Units[Unit];
	const EBattleTile Tile = Cells[Mover.Cell].Tile;
	if (Tile == EBattleTile::Seed)
	{
		SetTile(Mover.Cell, EBattleTile::Ground);
		if (Mover.bPlayer)
		{
			FGardenSeed Seed;
			Seed.MinRarity = GardenRules::RollRarity(Random, false, Pity);
			FoundSeeds.Add(Seed);
			Say(TEXT("Найдено семечко!"));
			Popup(Mover.Cell, TEXT("+семя"));
		}
		else
		{
			Say(FString::Printf(TEXT("%s съел(а) семечко!"), *Mover.Name));
		}
		return;
	}
	if (StopsWalking(Mover.Cell))
	{
		const int32 Exit = Landing(Unit, Mover.Cell);
		if (Tile == EBattleTile::Wormhole && Mover.Boss == EBossKind::None && Mover.History.Num() > 0)
		{
			SetTile(Mover.Cell, EBattleTile::Ground);
			Mover.Health = Mover.History[FMath::Max(0, Mover.History.Num() - 3)].Health;
			Mover.Poison = 0;
			Emit(EBattleEvent::Warp, Unit, Exit);
			Emit(EBattleEvent::Health, Unit, Exit, Mover.Health, TEXT("назад!"));
			Say(FString::Printf(TEXT("%s: унесло в прошлое"), *Mover.Name));
			Mover.Cell = Exit;
		}
		else if (Exit != Mover.Cell)
		{
			Mover.Cell = Exit;
			Emit(EBattleEvent::Warp, Unit, Exit);
			Popup(Exit, TEXT("прыг!"));
			Say(FString::Printf(TEXT("%s: прыжок через портал"), *Mover.Name));
		}
		else if (Tile == EBattleTile::Portal)
		{
			Say(TEXT("Портал занят с другой стороны"));
		}
		return;
	}
	if (Mover.Has(PlantAbility::BogStep))
	{
		return;
	}
	if (Tile == EBattleTile::Thorns)
	{
		Hurt(Unit, 9 + Stage, INDEX_NONE);
	}
	else if (Tile == EBattleTile::Spores)
	{
		SetTile(Mover.Cell, EBattleTile::Ground);
		Mover.Poison = FMath::Max(Mover.Poison, 3);
		Popup(Mover.Cell, TEXT("яд"));
	}
	else if (Tile == EBattleTile::Bomb)
	{
		Explode(Mover.Cell);
	}
}

void FBattle::MoveTo(int32 Unit, int32 Cell)
{
	// The path has to be found before the move is spent.
	const TArray<int32> Path = WalkPath(Unit, Cell);
	Units[Unit].bMoved = true;
	const int32 From = Units[Unit].Cell;
	if (From == Cell)
	{
		return;
	}
	Units[Unit].Cell = Cell;
	if (Cells[From].Tile == EBattleTile::Portal && Cells[Cell].Tile == EBattleTile::Portal)
	{
		Emit(EBattleEvent::Warp, Unit, Cell);
		Popup(Cell, TEXT("прыг!"));
		return;
	}
	for (const int32 Step : Path)
	{
		Emit(EBattleEvent::Walk, Unit, Step);
	}
	EnterCell(Unit);
}

void FBattle::PushUnit(int32 Unit, int32 Source, int32 Amount)
{
	if (Units[Unit].Boss != EBossKind::None || Units[Unit].Has(PlantAbility::DeepRoots))
	{
		return;
	}
	const bool bAway = Amount > 0;
	int32 Previous = INDEX_NONE;
	for (int32 Step = FMath::Abs(Amount); Step > 0 && Units[Unit].IsAlive(); --Step)
	{
		const int32 Cell = Units[Unit].Cell;
		// Pulled units always take the shortest way, pushed ones fly straight.
		int32 Toward = INDEX_NONE;
		for (const int32 Side : Arena.Cells[Cell].Next)
		{
			if (Side != INDEX_NONE && (Toward == INDEX_NONE || Distance(Side, Source) < Distance(Toward, Source)))
			{
				Toward = Side;
			}
		}
		const int32 Next = !bAway ? Toward : Arena.Ahead(Previous != INDEX_NONE ? Previous : Toward, Cell);
		if (Next == Source)
		{
			return;
		}
		if (Next == INDEX_NONE || Cells[Next].Tile == EBattleTile::Rock || UnitAt(Next) != INDEX_NONE)
		{
			if (bAway)
			{
				const int32 Crash = 6 + Stage;
				const int32 Other = Next == INDEX_NONE ? INDEX_NONE : UnitAt(Next);
				Hurt(Unit, Crash, INDEX_NONE);
				if (Other != INDEX_NONE)
				{
					Hurt(Other, Crash, INDEX_NONE);
				}
			}
			return;
		}
		const bool bWarp = StopsWalking(Next);
		const int32 Fall = Arena.Cells[Cell].Height - Arena.Cells[Next].Height;
		Previous = Cell;
		Units[Unit].Cell = Next;
		Emit(EBattleEvent::Walk, Unit, Next);
		EnterCell(Unit);
		if (bWarp)
		{
			if (!Units[Unit].bPlayer)
			{
				Cheer(4, TEXT("вышвырнул в портал"));
			}
			return;
		}
		if (bAway && Fall > 0)
		{
			Hurt(Unit, 5 + Stage, INDEX_NONE);
		}
	}
}

void FBattle::Use(int32 Unit, int32 Slot, int32 Cell)
{
	const bool bBasic = !Units[Unit].Abilities.IsValidIndex(Slot);
	const FAbilityInfo& Info = SlotInfo(Units[Unit], Slot);
	const int32 From = Units[Unit].Cell;
	const bool bPlayer = Units[Unit].bPlayer;
	const float Attack = static_cast<float>(Units[Unit].Attack);

	Units[Unit].bActed = true;
	Emit(EBattleEvent::Act, Unit, Cell, bBasic ? INDEX_NONE : Units[Unit].Abilities[Slot].Id);
	if (!bBasic)
	{
		Units[Unit].Abilities[Slot].Cooldown = Info.Cooldown;
		Say(FString::Printf(TEXT("%s: %s"), *Units[Unit].Name, Info.Name));
	}

	if (Info.Target == EAbilityTarget::Ally)
	{
		for (int32 Index = 0; Index < Units.Num(); ++Index)
		{
			FBattleUnit& Ally = Units[Index];
			if (!Ally.IsAlive() || Ally.bPlayer != bPlayer || AreaDistance(Ally.Cell, Cell) > Info.Radius)
			{
				continue;
			}
			HealUnit(Index, FMath::RoundToInt32(Attack * Info.Heal));
			if (Info.Shield > 0.f)
			{
				Ally.Shield = FMath::Max(Ally.Shield, FMath::RoundToInt32(Attack * Info.Shield));
			}
			if (Info.bRefresh)
			{
				Ally.bMoved = Ally.Root > 0;
				Ally.bActed = false;
				Popup(Ally.Cell, TEXT("ещё ход!"));
			}
		}
		return;
	}

	// Fix the target list first: pushes and explosions move units around.
	TArray<int32> Targets;
	for (int32 Index = 0; Index < Units.Num(); ++Index)
	{
		if (Units[Index].IsAlive() && AreaDistance(Units[Index].Cell, Cell) <= Info.Radius
			&& (Units[Index].bPlayer != bPlayer || Info.bFriendlyFire))
		{
			Targets.Add(Index);
		}
	}

	const bool bTwice = bBasic && Units[Unit].Has(PlantAbility::TwinBud);
	const int32 Amount = FMath::RoundToInt32(Attack * DamageMultiplier(Units[Unit], From, Slot) * (bTwice ? 0.65f : 1.f));
	int32 Dealt = 0;
	for (const int32 Target : Targets)
	{
		for (int32 Hit = 0; Hit < (bTwice ? 2 : 1); ++Hit)
		{
			Dealt += Hurt(Target, Amount, Unit);
		}
		if (!Units[Target].IsAlive())
		{
			continue;
		}
		Units[Target].Poison = FMath::Max(Units[Target].Poison, Info.Poison);
		if (Units[Target].Boss == EBossKind::None)
		{
			Units[Target].Sleep = FMath::Max(Units[Target].Sleep, Info.Sleep);
			Units[Target].Root = FMath::Max(Units[Target].Root, Info.Root);
		}
		if (Info.Push != 0)
		{
			PushUnit(Target, From, Info.Push);
		}
	}
	if (Info.Drain > 0.f)
	{
		HealUnit(Unit, FMath::RoundToInt32(Dealt * Info.Drain));
	}
	if (Info.Damage > 0.f)
	{
		for (int32 Other = 0; Other < Arena.Num(); ++Other)
		{
			if (Cells[Other].Tile == EBattleTile::Bomb && AreaDistance(Other, Cell) <= Info.Radius)
			{
				Explode(Other);
			}
		}
	}
	CheckEnd();
}

void FBattle::CheckEnd()
{
	if (IsOver())
	{
		return;
	}
	bool bPlayerAlive = false;
	bool bEnemyAlive = false;
	bool bBossAlive = false;
	for (const FBattleUnit& Unit : Units)
	{
		bPlayerAlive |= Unit.bPlayer && Unit.IsAlive();
		bEnemyAlive |= !Unit.bPlayer && Unit.IsAlive();
		bBossAlive |= Unit.Boss != EBossKind::None && Unit.IsAlive();
	}
	if (!bPlayerAlive)
	{
		Phase = EBattlePhase::Lost;
		Say(TEXT("Поражение"));
	}
	else if (!bEnemyAlive || (IsBossStage(Stage) && !bBossAlive))
	{
		Phase = EBattlePhase::Won;
		Say(TEXT("ПОБЕДА!"));
		int32 Survivors = 0;
		bool bBarelyAlive = true;
		for (const FBattleUnit& Unit : Units)
		{
			if (Unit.bPlayer && Unit.IsAlive())
			{
				++Survivors;
				bBarelyAlive &= Unit.Health * 4 <= Unit.MaxHealth;
			}
		}
		if (Survivors == 1 && bBarelyAlive)
		{
			Cheer(15, TEXT("победа на волоске"));
		}
		Cheer((8 + 2 * Stage) * (IsBossStage(Stage) ? 3 : 1), TEXT("выигрыш"));
		RollPods();
	}
}

void FBattle::RollPods()
{
	for (int32 Index = 0; Index < 3; ++Index)
	{
		FGardenSeed Seed;
		Seed.MinRarity = GardenRules::RollRarity(Random, IsBossStage(Stage), Pity);
		Pods.Add(Seed);
	}
}

void FBattle::StartTeamTurn(bool bPlayer)
{
	for (int32 Index = 0; Index < Units.Num(); ++Index)
	{
		if (Units[Index].bPlayer != bPlayer || !Units[Index].IsAlive())
		{
			continue;
		}
		FBattleUnit& Unit = Units[Index];
		FBattleMoment Moment;
		Moment.Cell = Unit.Cell;
		Moment.Health = Unit.Health;
		Unit.History.Add(Moment);
		Unit.bMoved = Unit.Root > 0 || Unit.Sleep > 0;
		Unit.bActed = Unit.Sleep > 0;
		Unit.Root = FMath::Max(0, Unit.Root - 1);
		Unit.Sleep = FMath::Max(0, Unit.Sleep - 1);
		for (FBattleAbility& Ability : Unit.Abilities)
		{
			Ability.Cooldown = FMath::Max(0, Ability.Cooldown - 1);
		}
		if (Unit.Has(PlantAbility::DeepRoots))
		{
			HealUnit(Index, ScaleInt(static_cast<float>(Unit.MaxHealth), 0.07f));
		}
		if (Unit.Poison > 0)
		{
			--Unit.Poison;
			Hurt(Index, 4 + Stage / 2, INDEX_NONE);
		}
		if (Turn >= DroughtTurn)
		{
			Hurt(Index, ScaleInt(static_cast<float>(Unit.MaxHealth), 0.1f), INDEX_NONE);
		}
	}
	CheckEnd();
}

void FBattle::Click(int32 Cell)
{
	if (Phase != EBattlePhase::Player || !Cells.IsValidIndex(Cell))
	{
		return;
	}
	const int32 Occupant = UnitAt(Cell);
	const int32 EnemiesBefore = CountEnemies();
	if (Selected != INDEX_NONE && IsValidTarget(Selected, Units[Selected].Cell, SelectedAbility, Cell))
	{
		Use(Selected, SelectedAbility, Cell);
		SelectedAbility = INDEX_NONE;
	}
	else if (Occupant != INDEX_NONE && Units[Occupant].bPlayer)
	{
		Selected = Occupant;
		Focus(Occupant);
		SelectedAbility = INDEX_NONE;
	}
	else if (SelectedAbility != INDEX_NONE)
	{
		SelectedAbility = INDEX_NONE;
	}
	else if (Selected != INDEX_NONE && Occupant == INDEX_NONE && Reach(Selected)[Cell] > 0)
	{
		MoveTo(Selected, Cell);
		CheckEnd();
	}

	if (EnemiesBefore - CountEnemies() >= 2)
	{
		Cheer(12, TEXT("двоих одним махом"));
	}

	if (Selected != INDEX_NONE && !Units[Selected].IsAlive())
	{
		Selected = INDEX_NONE;
		SelectedAbility = INDEX_NONE;
	}
}

void FBattle::SelectAbility(int32 Slot)
{
	if (Phase != EBattlePhase::Player || Selected == INDEX_NONE || !Units[Selected].Abilities.IsValidIndex(Slot))
	{
		return;
	}
	SelectedAbility = SelectedAbility == Slot ? INDEX_NONE : Slot;
}

void FBattle::EndTurn()
{
	if (Phase != EBattlePhase::Player)
	{
		return;
	}
	Phase = EBattlePhase::Enemy;
	Selected = INDEX_NONE;
	SelectedAbility = INDEX_NONE;
	EnemyDelay = EnemyStepSeconds;
	bEnemyShown = false;

	bool bBlast = false;
	for (FBattleCell& Cell : Cells)
	{
		bBlast |= Cell.bMarked;
	}
	if (bBlast)
	{
		for (int32 Index = 0; Index < Cells.Num(); ++Index)
		{
			if (Cells[Index].bMarked)
			{
				Emit(EBattleEvent::Blast, INDEX_NONE, Index);
			}
		}
		for (int32 Index = 0; Index < Units.Num(); ++Index)
		{
			if (Cells[Units[Index].Cell].bMarked && Units[Index].Boss == EBossKind::None)
			{
				Hurt(Index, 24 + 3 * Stage, INDEX_NONE);
			}
		}
		for (FBattleCell& Cell : Cells)
		{
			Cell.bMarked = false;
		}
		CheckEnd();
	}
	if (!IsOver())
	{
		StartTeamTurn(false);
	}
}

void FBattle::Retreat()
{
	if (!IsOver())
	{
		Phase = EBattlePhase::Lost;
		Say(TEXT("Отступление"));
	}
}

void FBattle::Tick(float DeltaTime)
{
	if (Phase == EBattlePhase::Enemy)
	{
		EnemyDelay -= DeltaTime;
		if (EnemyDelay <= 0.f)
		{
			EnemyDelay = EnemyStepSeconds;
			const int32 Enemy = NextEnemy();
			if (Enemy != INDEX_NONE && !bEnemyShown)
			{
				// Turn the camera first, so that the move itself is seen.
				Focus(Enemy);
				bEnemyShown = true;
			}
			else
			{
				StepEnemy();
				bEnemyShown = false;
			}
		}
	}
}

int32 FBattle::NextEnemy() const
{
	for (int32 Index = 0; Index < Units.Num(); ++Index)
	{
		if (!Units[Index].bPlayer && Units[Index].IsAlive() && !(Units[Index].bMoved && Units[Index].bActed))
		{
			return Index;
		}
	}
	return INDEX_NONE;
}

bool FBattle::StepEnemy()
{
	if (Phase != EBattlePhase::Enemy)
	{
		return false;
	}
	const int32 Enemy = NextEnemy();
	if (Enemy != INDEX_NONE)
	{
		if (Units[Enemy].Boss != EBossKind::None && Turn % 2 == 1)
		{
			BossSpecial(Enemy);
		}
		if (!IsOver())
		{
			PlayUnit(Enemy);
		}
		return true;
	}
	++Turn;
	Phase = EBattlePhase::Player;
	if (Turn == DroughtTurn)
	{
		Say(TEXT("Началась засуха: все теряют здоровье!"));
	}
	StartTeamTurn(true);
	SelectStrongest();
	return false;
}

void FBattle::BossSpecial(int32 Unit)
{
	const int32 BossCell = Units[Unit].Cell;
	if (Units[Unit].Boss == EBossKind::WeedKing)
	{
		int32 Minions = 0;
		for (const FBattleUnit& Other : Units)
		{
			Minions += !Other.bPlayer && Other.IsAlive() && Other.Boss == EBossKind::None ? 1 : 0;
		}
		for (int32 Cell = 0; Cell < Arena.Num() && Minions < MaxMinions; ++Cell)
		{
			if (Distance(Cell, BossCell) == 1 && UnitAt(Cell) == INDEX_NONE && Cells[Cell].Tile != EBattleTile::Rock && !IsTrap(Cell))
			{
				AddEnemy(Cell, EBossKind::None);
				FBattleUnit& Weed = Units[Units.Num() - 1];
				Weed.Name = TEXT("Сорняк");
				Weed.Species = INDEX_NONE;
				Weed.MaxHealth = ScaleInt(static_cast<float>(Weed.MaxHealth), 0.4f);
				Weed.Health = Weed.MaxHealth;
				Weed.Attack = ScaleInt(static_cast<float>(Weed.Attack), 0.6f);
				Weed.Abilities.SetNum(0);
				Weed.bMoved = true;
				Weed.bActed = true;
				Popup(Cell, TEXT("расти!"));
				Say(TEXT("Король призывает сорняк"));
				return;
			}
		}
		return;
	}

	TArray<int32> Victims;
	int32 Farthest = INDEX_NONE;
	for (int32 Index = 0; Index < Units.Num(); ++Index)
	{
		if (Units[Index].bPlayer && Units[Index].IsAlive())
		{
			Victims.Add(Index);
			if (Farthest == INDEX_NONE || Distance(Units[Index].Cell, BossCell) > Distance(Units[Farthest].Cell, BossCell))
			{
				Farthest = Index;
			}
		}
	}
	if (Victims.Num() == 0)
	{
		return;
	}
	if (Units[Unit].Boss == EBossKind::HungryMaw)
	{
		Say(FString::Printf(TEXT("Пасть тянет к себе: %s"), *Units[Farthest].Name));
		PushUnit(Farthest, BossCell, -4);
		CheckEnd();
		return;
	}
	const int32 Center = Units[Victims[Random.RandRange(0, Victims.Num() - 1)]].Cell;
	for (int32 Cell = 0; Cell < Arena.Num(); ++Cell)
	{
		if (AreaDistance(Cell, Center) <= 1)
		{
			Cells[Cell].bMarked = true;
		}
	}
	Say(TEXT("Тыква целится! Уходите с отмеченных клеток"));
}

float FBattle::ScorePosition(int32 Unit, int32 Cell) const
{
	const FBattleUnit& Mover = Units[Unit];
	float Score = 6.f * TerrainFactor(Mover, Cell) + 2.f * Arena.Cells[Cell].Height;
	if (Cell != Mover.Cell)
	{
		if (IsTrap(Cell) && !Mover.Has(PlantAbility::BogStep))
		{
			Score -= 25.f;
		}
		if (Cells[Cell].Tile == EBattleTile::Seed)
		{
			Score += Mover.bPlayer ? 12.f : 4.f;
		}
	}
	if (Cells[Cell].bMarked)
	{
		Score -= 30.f;
	}
	int32 Nearest = Arena.Num();
	for (const FBattleUnit& Other : Units)
	{
		if (Other.IsAlive() && Other.bPlayer != Mover.bPlayer)
		{
			Nearest = FMath::Min(Nearest, Distance(Cell, Other.Cell));
		}
	}
	return Score - 1.5f * FMath::Abs(Nearest - Mover.Range);
}

float FBattle::ScoreAction(int32 Unit, int32 From, int32 Slot, int32 Cell) const
{
	const FBattleUnit& Source = Units[Unit];
	const FAbilityInfo& Info = SlotInfo(Source, Slot);
	float Score = 0.f;
	for (int32 Index = 0; Index < Units.Num(); ++Index)
	{
		const FBattleUnit& Other = Units[Index];
		const int32 OtherCell = Index == Unit ? From : Other.Cell;
		const int32 Area = AreaDistance(OtherCell, Cell);
		if (!Other.IsAlive())
		{
			continue;
		}
		const bool bAlly = Other.bPlayer == Source.bPlayer;
		const float Side = bAlly ? -1.2f : 1.f;

		if (Info.Target == EAbilityTarget::Enemy && Cells[Cell].Tile == EBattleTile::Bomb && Area <= 1)
		{
			Score += Side * FMath::Min(20 + 2 * Stage, Other.Health);
		}
		if (Area > Info.Radius)
		{
			continue;
		}
		if (Info.Target == EAbilityTarget::Ally)
		{
			if (bAlly)
			{
				Score += FMath::Min(Source.Attack * Info.Heal, static_cast<float>(Other.MaxHealth - Other.Health));
				Score += Other.Shield == 0 ? 0.5f * Source.Attack * Info.Shield : 0.f;
				Score += Info.bRefresh && Other.bActed ? 20.f : 0.f;
			}
			continue;
		}
		if (bAlly && !Info.bFriendlyFire)
		{
			continue;
		}
		const int32 Damage = PreviewDamage(Unit, From, Slot, Index);
		Score += Side * FMath::Min(Damage, Other.Health);
		Score += Damage >= Other.Health ? Side * 25.f : 0.f;
		Score += Other.Poison == 0 ? Side * 3.f * Info.Poison : 0.f;
		if (Other.Boss == EBossKind::None)
		{
			Score += Side * (12.f * Info.Sleep + 3.f * Info.Root + 2.f * FMath::Abs(Info.Push));
		}
	}
	return Score;
}

void FBattle::PlayUnit(int32 Unit)
{
	int32 BestCell = Units[Unit].Cell;
	int32 BestSlot = INDEX_NONE;
	int32 BestTarget = INDEX_NONE;
	float BestScore = -1.e9f;

	const TArray<int32> Cost = Reach(Unit);
	for (int32 From = 0; From < Arena.Num(); ++From)
	{
		if (Cost[From] < 0)
		{
			continue;
		}
		// A portal or a wormhole takes the unit elsewhere before it can act.
		const bool bWarp = From != Units[Unit].Cell && StopsWalking(From);
		const int32 Stand = bWarp ? Landing(Unit, From) : From;
		float Position = ScorePosition(Unit, Stand);
		if (bWarp && Cells[From].Tile == EBattleTile::Wormhole && Units[Unit].Boss == EBossKind::None && Units[Unit].History.Num() > 0)
		{
			Position += Units[Unit].History[FMath::Max(0, Units[Unit].History.Num() - 3)].Health - Units[Unit].Health;
		}
		if (Position > BestScore)
		{
			BestScore = Position;
			BestCell = From;
			BestTarget = INDEX_NONE;
		}
		for (int32 Slot = INDEX_NONE; Slot < Units[Unit].Abilities.Num(); ++Slot)
		{
			for (int32 Cell = 0; Cell < Arena.Num(); ++Cell)
			{
				if (!IsValidTarget(Unit, Stand, Slot, Cell))
				{
					continue;
				}
				const float Score = ScoreAction(Unit, Stand, Slot, Cell);
				if (Score > 0.f && Position + Score > BestScore)
				{
					BestScore = Position + Score;
					BestCell = From;
					BestSlot = Slot;
					BestTarget = Cell;
				}
			}
		}
	}

	MoveTo(Unit, BestCell);
	// The walk itself may have changed the board.
	if (BestTarget != INDEX_NONE && Units[Unit].IsAlive() && IsValidTarget(Unit, Units[Unit].Cell, BestSlot, BestTarget))
	{
		Use(Unit, BestSlot, BestTarget);
	}
	Units[Unit].bMoved = true;
	Units[Unit].bActed = true;
	CheckEnd();
}
