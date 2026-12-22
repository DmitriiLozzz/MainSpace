#pragma once

#include "CoreMinimal.h"
#include "GardenTypes.generated.h"

UENUM()
enum class EPlantRarity : uint8
{
	Common,
	Rare,
	Epic,
	Legendary,
	Mythic
};

/** A plant instance. Species, trait and abilities are indices into the tables in GardenRules. */
USTRUCT()
struct FGardenPlant
{
	GENERATED_BODY()

	UPROPERTY() bool bOccupied = false;
	UPROPERTY() int32 Species = 0;
	UPROPERTY() int32 Trait = 0;
	UPROPERTY() EPlantRarity Rarity = EPlantRarity::Common;
	UPROPERTY() TArray<int32> Abilities;

	// All stats are 0..100.
	UPROPERTY() float Water = 80.f;
	UPROPERTY() float Vitality = 100.f;
	UPROPERTY() float Growth = 0.f;
	UPROPERTY() float Energy = 100.f;

	UPROPERTY() bool bAphids = false;

	/** Set by a fight. Energy does not recover until the player tends the plant. */
	UPROPERTY() bool bNeedsCare = false;
};

USTRUCT()
struct FGardenSeed
{
	GENERATED_BODY()

	/** Ability passed on by a dried plant, or INDEX_NONE for an ordinary seed. */
	UPROPERTY() int32 InheritedAbility = INDEX_NONE;

	/** The plant will be at least this rare. */
	UPROPERTY() EPlantRarity MinRarity = EPlantRarity::Common;
};

USTRUCT()
struct FHerbariumEntry
{
	GENERATED_BODY()

	UPROPERTY() FGardenPlant Plant;
	UPROPERTY() int32 AdsWatched = 0;
	UPROPERTY() bool bSeedTaken = false;
};

USTRUCT()
struct FGardenState
{
	GENERATED_BODY()

	UPROPERTY() TArray<FGardenPlant> Pots;
	UPROPERTY() TArray<FGardenSeed> Seeds;
	UPROPERTY() TArray<FHerbariumEntry> Herbarium;

	/** Seconds until the bee can be woken again. */
	UPROPERTY() float BeeCooldown = 0.f;

	/** Seconds until the next free seed. */
	UPROPERTY() float FreeSeedCooldown = 0.f;

	/** Next battle, starting from 1. Every third one is a boss. */
	UPROPERTY() int32 Stage = 1;

	/** Pods opened since the last legendary: raises the chance of the next one. */
	UPROPERTY() int32 Pity = 0;

	/** Vacation mode: garden time stands still. */
	UPROPERTY() bool bVacation = false;
};
