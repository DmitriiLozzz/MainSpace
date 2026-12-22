#pragma once

#include "CoreMinimal.h"
#include "PlantModels.h"

/** Parts that move together. */
enum class EPortGroup : uint8
{
	Fixed,
	CrowdA,
	CrowdB,
	CrowdC,
	ShipNear,
	ShipFar,
	Count
};

struct FPortPart
{
	FModelPart Part;
	EPortGroup Group = EPortGroup::Fixed;
	bool bGlow = false;	// Neon: not affected by light.
};

/**
 * The pirate port around the arena. The arena hangs at the origin and is about 80 units in radius,
 * the viewer looks along +X and down by ViewPitch degrees.
 */
namespace PortModel
{
	constexpr double ViewPitch = 18.0;

	TArray<FPortPart> Build();
}
