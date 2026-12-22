#pragma once

#include "CoreMinimal.h"

enum class EPlantElement : uint8
{
	Water,
	Sun,
	Shade,
	Earth
};

struct FSpeciesInfo
{
	const TCHAR* Name;
	EPlantElement Element;
	int32 Health;
	int32 Attack;
	int32 Range;
	int32 Move;
};

enum class EAbilityTarget : uint8
{
	Passive,
	Enemy,
	Ally
};

/** Active abilities are fully described by data. Passive ones are looked up by id, see PlantAbility. */
struct FAbilityInfo
{
	const TCHAR* Name;
	const TCHAR* Description;
	EAbilityTarget Target = EAbilityTarget::Passive;
	int32 Range = 0;
	int32 Radius = 0;
	int32 Cooldown = 0;
	float Damage = 0.f;	// Multipliers of the attack stat.
	float Heal = 0.f;
	float Shield = 0.f;
	float Drain = 0.f;	// Share of dealt damage returned as health.
	int32 Push = 0;		// Negative pulls.
	int32 Poison = 0;
	int32 Sleep = 0;
	int32 Root = 0;
	bool bFriendlyFire = false;
	bool bRefresh = false;	// The ally may move and act again.
};

/** Ids with special handling in battle. */
namespace PlantAbility
{
	constexpr int32 ThornArmor = 0;
	constexpr int32 DeepRoots = 3;
	constexpr int32 StoneBark = 10;
	constexpr int32 TwinBud = 12;
	constexpr int32 BogStep = 13;
	constexpr int32 SunStrike = 14;
	constexpr int32 SecondWind = 19;
	constexpr int32 LastPetal = 23;
}

/** Saves store indices into these tables: only append, never reorder. */
namespace PlantCatalog
{
	constexpr int32 CommonSpeciesCount = 12;
	constexpr int32 SpeciesCount = 16;
	constexpr int32 CommonAbilityCount = 24;
	constexpr int32 AbilityCount = 27;

	const FSpeciesInfo& Species(int32 Index);
	const FAbilityInfo& Ability(int32 Index);
	const TCHAR* ElementName(EPlantElement Element);
}
