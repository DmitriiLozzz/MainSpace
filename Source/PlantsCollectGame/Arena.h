#pragma once

#include "CoreMinimal.h"

enum class EArenaShape : uint8
{
	Box,	// Closed room: floor, walls and ceiling are all walkable.
	Tube,	// Inside of a pipe.
	Pit	// Stepped pit, the centre is the lowest.
};

/** A square cell on the inner surface of the arena. The normal points inside. */
struct FArenaCell
{
	FVector Position = FVector::ZeroVector;
	FVector Normal = FVector::UpVector;
	FVector Tangent = FVector::ForwardVector;
	double Width = 100.0;	// Along the tangent.
	double Length = 100.0;
	double Thickness = 14.0;
	int32 Height = 0;	// Pit tier.
	int32 Face = 0;		// Box face.

	/** Cells across each edge. Going straight means entering through edge N and leaving through N + 2. */
	int32 Next[4] = { INDEX_NONE, INDEX_NONE, INDEX_NONE, INDEX_NONE };
};

/** Shape of the battlefield: a graph of cells placed in space. */
struct FArena
{
	static constexpr double CellSize = 100.0;

	EArenaShape Shape = EArenaShape::Box;
	TArray<FArenaCell> Cells;
	double Radius = 1.0;

	void Build(EArenaShape InShape);

	int32 Num() const { return Cells.Num(); }

	/** Steps between cells. */
	int32 Distance(int32 A, int32 B) const { return Steps[A * Num() + B]; }

	/** Same, but diagonal steps count as one: used for blast areas. */
	int32 AreaDistance(int32 A, int32 B) const { return AreaSteps[A * Num() + B]; }

	/** The cell straight ahead of To for someone who came from From, or INDEX_NONE at the brink. */
	int32 Ahead(int32 From, int32 To) const;

	static const TCHAR* Name(EArenaShape InShape);

private:
	TArray<int32> Steps;
	TArray<int32> AreaSteps;
};
