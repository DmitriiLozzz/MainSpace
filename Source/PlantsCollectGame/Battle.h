#pragma once

#include "CoreMinimal.h"
#include "Math/RandomStream.h"
#include "Arena.h"
#include "GardenTypes.h"
#include "PlantCatalog.h"

enum class EBattleTile : uint8
{
	Ground,
	Rock,
	Swamp,
	Sun,
	Shade,
	Thorns,
	Spores,
	Bomb,
	Seed,
	Portal,	// Two linked cells.
	Wormhole	// Returns a unit to where and how it was two turns ago, then collapses.
};

enum class EBattlePhase : uint8
{
	Player,
	Enemy,
	Won,
	Lost
};

enum class EBossKind : uint8
{
	None,
	WeedKing,	// Summons weeds.
	RottenPumpkin,	// Marks an area that explodes a turn later.
	HungryMaw	// Drags the farthest plant to itself.
};

struct FBattleAbility
{
	int32 Id = 0;
	int32 Cooldown = 0;
};

struct FBattleMoment
{
	int32 Cell = 0;
	int32 Health = 1;
};

struct FBattleUnit
{
	/** State at the start of every own turn, for wormholes. */
	TArray<FBattleMoment> History;

	FString Name;
	int32 Cell = 0;
	int32 Pot = INDEX_NONE;
	int32 Species = INDEX_NONE;	// INDEX_NONE for a weed.
	bool bPlayer = false;
	EBossKind Boss = EBossKind::None;
	EPlantElement Element = EPlantElement::Earth;
	EPlantRarity Rarity = EPlantRarity::Common;
	TArray<FBattleAbility> Abilities;

	int32 MaxHealth = 1;
	int32 Health = 1;
	int32 Attack = 1;
	int32 Range = 1;
	int32 Move = 3;

	int32 Shield = 0;
	int32 Poison = 0;
	int32 Sleep = 0;
	int32 Root = 0;
	bool bMoved = false;
	bool bActed = false;
	bool bSecondWindUsed = false;
	bool bEnraged = false;

	bool IsAlive() const { return Health > 0; }
	bool Has(int32 AbilityId) const;
};

struct FBattleCell
{
	EBattleTile Tile = EBattleTile::Ground;
	bool bMarked = false;	// Will explode at the start of the next enemy turn.
};

enum class EBattleEvent : uint8
{
	Walk,	// Unit steps or is thrown to Cell.
	Warp,	// Unit jumps to Cell.
	Act,	// Unit uses an ability on Cell. Amount is the ability id, INDEX_NONE for the basic attack.
	Health,	// Unit now has Amount health, Text tells the change.
	Blast,	// Something explodes at Cell.
	Tile,	// Cell now has tile Amount.
	Text	// Text appears over Cell.
};

/** The rules act at once and write down what happened, the arena plays it back in order. */
struct FBattleEvent
{
	EBattleEvent Kind = EBattleEvent::Text;
	int32 Unit = INDEX_NONE;
	int32 Cell = INDEX_NONE;
	int32 Amount = 0;
	FString Text;
};

/** One turn-based fight on the surface of an arena. Pure rules without engine objects. */
struct FBattle
{
	static constexpr int32 SquadLimit = 3;

	FArena Arena;
	TArray<FBattleCell> Cells;	// Same indices as Arena.Cells.
	TArray<FBattleUnit> Units;
	TArray<FString> Log;
	TArray<FBattleEvent> Events;
	TArray<FGardenSeed> FoundSeeds;

	/** Victory reward: the player opens one of three pods. */
	TArray<FGardenSeed> Pods;
	int32 ChosenPod = INDEX_NONE;

	/** Coins thrown by the crowd: paid for spectacle, victory adds a prize. */
	int32 Coins = 0;

	EBattlePhase Phase = EBattlePhase::Player;
	int32 Stage = 1;
	int32 Turn = 1;
	int32 Selected = INDEX_NONE;
	int32 SelectedAbility = INDEX_NONE;	// Slot of the selected unit, INDEX_NONE for the basic attack.

	/** Unit the camera should show. The serial changes with every request. */
	int32 FocusUnit = INDEX_NONE;
	int32 FocusSerial = 0;

	void Start(const FGardenState& State, const TArray<int32>& Squad, int32 Seed);

	// Player input.
	void Click(int32 Cell);
	void SelectAbility(int32 Slot);
	void EndTurn();
	void Retreat();

	/** Plays enemy moves one by one. Call only when the previous events have been shown. */
	void Tick(float DeltaTime);

	// Queries.
	int32 UnitAt(int32 Cell) const;
	TArray<int32> Reach(int32 Unit) const;
	bool IsValidTarget(int32 Unit, int32 From, int32 Slot, int32 Cell) const;
	int32 PreviewDamage(int32 Unit, int32 From, int32 Slot, int32 Target) const;
	bool IsOver() const { return Phase == EBattlePhase::Won || Phase == EBattlePhase::Lost; }

	/** Picks and plays the best move for a unit of either side. */
	void PlayUnit(int32 Unit);
	bool StepEnemy();

	static bool IsBossStage(int32 InStage) { return InStage % 3 == 0; }
	static EArenaShape ShapeOf(int32 InStage);
	static const TCHAR* BiomeName(int32 InStage);
	static const TCHAR* TileName(EBattleTile Tile);

private:
	FRandomStream Random;
	int32 Pity = 0;
	float EnemyDelay = 0.f;
	bool bEnemyShown = false;

	int32 Distance(int32 A, int32 B) const { return Arena.Distance(A, B); }
	int32 AreaDistance(int32 A, int32 B) const { return Arena.AreaDistance(A, B); }

	/** Attacking from a higher tier reaches one cell further. */
	int32 HeightBonus(int32 From, int32 To) const { return Arena.Cells[From].Height > Arena.Cells[To].Height ? 1 : 0; }

	void Focus(int32 Unit);
	int32 NextEnemy() const;
	TArray<int32> CellsAround(int32 Center) const;
	void BuildBoard(const TArray<int32>& Reserved);
	bool IsConnected() const;
	bool ArePortalsFar() const;
	void AddEnemy(int32 Cell, EBossKind Boss);
	void RollPods();

	bool IsTrap(int32 Cell) const;
	bool StopsWalking(int32 Cell) const;

	/** Where a unit ends up after stepping on a cell: differs for portals and wormholes. */
	int32 Landing(int32 Unit, int32 Cell) const;
	int32 CountEnemies() const;
	void Cheer(int32 Amount, const TCHAR* Reason);
	float TerrainFactor(const FBattleUnit& Unit, int32 Cell) const;
	float DamageMultiplier(const FBattleUnit& Unit, int32 From, int32 Slot) const;
	float ScoreAction(int32 Unit, int32 From, int32 Slot, int32 Cell) const;
	float ScorePosition(int32 Unit, int32 Cell) const;

	int32 StepCost(const FBattleUnit& Unit, int32 From, int32 To) const;
	TArray<int32> WalkPath(int32 Unit, int32 Cell) const;
	void SelectStrongest();

	void Emit(EBattleEvent Kind, int32 Unit, int32 Cell, int32 Amount = 0, const FString& Text = FString());
	void SetTile(int32 Cell, EBattleTile Tile);
	void MoveTo(int32 Unit, int32 Cell);
	void EnterCell(int32 Unit);
	void Use(int32 Unit, int32 Slot, int32 Cell);
	void PushUnit(int32 Unit, int32 Source, int32 Amount);
	int32 Hurt(int32 Target, int32 Amount, int32 Attacker);
	void HealUnit(int32 Unit, int32 Amount);
	void Explode(int32 Cell);
	void BossSpecial(int32 Unit);
	void StartTeamTurn(bool bPlayer);
	void CheckEnd();

	void Popup(int32 Cell, const FString& Text);
	void Say(const FString& Text);
};
