#pragma once

#include "CoreMinimal.h"
#include "Math/RandomStream.h"
#include "GardenTypes.h"

/** Garden simulation. No engine objects here: time and randomness are passed in. Actions return a message for the player. */
namespace GardenRules
{
	constexpr int32 PotCount = 6;

	void InitNewGarden(FGardenState& State);

	/** Repairs a loaded save whose tables or pot count no longer match the code. */
	void Sanitize(FGardenState& State);

	void Advance(FGardenState& State, double Seconds, FRandomStream& Random);

	FString PlantSeed(FGardenState& State, int32 Pot, FRandomStream& Random);
	FString Water(FGardenState& State, int32 Pot);
	FString RemoveAphids(FGardenState& State, int32 Pot);
	FString Pollinate(FGardenState& State, int32 Pot);
	FString Tend(FGardenState& State, int32 Pot);
	FString Release(FGardenState& State, int32 Pot);

	FString WatchAd(FGardenState& State, int32 Entry);
	FString TakeSeed(FGardenState& State, int32 Entry, FRandomStream& Random);

	/** Rolls loot rarity. Pity makes legendary and better more likely after a dry streak. */
	EPlantRarity RollRarity(FRandomStream& Random, bool bBoss, int32 Pity);

	/** Adds a seed unless the bag is full. */
	bool AddSeed(FGardenState& State, const FGardenSeed& Seed);

	FString Buy(FGardenState& State, int32 Offer, FRandomStream& Random);
	FString MerchantName(const FGardenState& State);

	/** Tires and wounds a plant after a battle. */
	void AfterBattle(FGardenPlant& Plant, bool bSurvived);

	bool CanFight(const FGardenPlant& Plant);
	bool HasFreePot(const FGardenState& State);
	int32 AdsToRevive(const FGardenPlant& Plant);
	float Power(const FGardenPlant& Plant);

	const TCHAR* RarityName(EPlantRarity Rarity);
	FString Name(const FGardenPlant& Plant);
	FString Describe(const FGardenPlant& Plant);
	FString Status(const FGardenPlant& Plant);
}
