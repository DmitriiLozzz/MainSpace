#pragma once

#include "CoreMinimal.h"
#include "Battle.h"

enum class EModelShape : uint8
{
	Cube,
	Sphere,
	Cone,
	Cylinder
};

/** One engine primitive of a plant. The plant looks along +X, stands at the origin and is about 100 units tall. */
struct FModelPart
{
	EModelShape Shape = EModelShape::Sphere;
	FVector Center = FVector::ZeroVector;
	FVector Size = FVector(10.0, 10.0, 10.0);	// In units, along Forward, the side and Up.
	FVector Up = FVector::UpVector;
	FVector Forward = FVector::ForwardVector;
	FLinearColor Color = FLinearColor::White;
	bool bHead = false;	// Sways more than the body.
};

namespace PlantModels
{
	/** Species INDEX_NONE is a weed. A boss has its own look whatever the species is. */
	TArray<FModelPart> Build(int32 Species, EBossKind Boss);
}
