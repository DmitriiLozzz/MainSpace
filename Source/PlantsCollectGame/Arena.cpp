#include "Arena.h"

namespace
{
	struct FArenaQuad
	{
		FVector Corners[4];
	};

	bool SamePoint(const FVector& A, const FVector& B)
	{
		return (A - B).SizeSquared() < 1.0;
	}

	bool SameEdge(const FArenaQuad& A, int32 EdgeA, const FArenaQuad& B, int32 EdgeB)
	{
		const FVector& A0 = A.Corners[EdgeA];
		const FVector& A1 = A.Corners[(EdgeA + 1) % 4];
		const FVector& B0 = B.Corners[EdgeB];
		const FVector& B1 = B.Corners[(EdgeB + 1) % 4];
		return (SamePoint(A0, B1) && SamePoint(A1, B0)) || (SamePoint(A0, B0) && SamePoint(A1, B1));
	}

	/** All-pairs breadth-first distances over an adjacency list. */
	void Measure(const TArray<TArray<int32>>& Links, TArray<int32>& Out)
	{
		const int32 Count = Links.Num();
		Out.SetNum(0);
		for (int32 Index = 0; Index < Count * Count; ++Index)
		{
			Out.Add(Count);
		}
		for (int32 Start = 0; Start < Count; ++Start)
		{
			TArray<int32> Queue;
			Queue.Add(Start);
			Out[Start * Count + Start] = 0;
			for (int32 Head = 0; Head < Queue.Num(); ++Head)
			{
				const int32 Cell = Queue[Head];
				for (const int32 Other : Links[Cell])
				{
					if (Out[Start * Count + Other] == Count)
					{
						Out[Start * Count + Other] = Out[Start * Count + Cell] + 1;
						Queue.Add(Other);
					}
				}
			}
		}
	}

	void AddBox(TArray<FArenaQuad>& Quads, TArray<int32>& Faces)
	{
		const int32 Sides[3] = { 4, 4, 3 };
		const FVector Axes[3] = { FVector(1, 0, 0), FVector(0, 1, 0), FVector(0, 0, 1) };
		for (int32 Face = 0; Face < 6; ++Face)
		{
			const int32 Axis = Face / 2;
			const int32 AxisU = (Axis + 1) % 3;
			const int32 AxisV = (Axis + 2) % 3;
			const FVector Origin = Axes[Axis] * ((Face % 2 == 0 ? 0.5 : -0.5) * Sides[Axis] * FArena::CellSize);
			const auto Corner = [&](int32 I, int32 J)
			{
				return Origin + Axes[AxisU] * ((I - Sides[AxisU] / 2.0) * FArena::CellSize) + Axes[AxisV] * ((J - Sides[AxisV] / 2.0) * FArena::CellSize);
			};
			for (int32 J = 0; J < Sides[AxisV]; ++J)
			{
				for (int32 I = 0; I < Sides[AxisU]; ++I)
				{
					Quads.Add(FArenaQuad{ { Corner(I, J), Corner(I + 1, J), Corner(I + 1, J + 1), Corner(I, J + 1) } });
					Faces.Add(Face);
				}
			}
		}
	}

	void AddTube(TArray<FArenaQuad>& Quads)
	{
		constexpr int32 Around = 12;
		constexpr int32 Across = 5;
		const double Angle = 2.0 * 3.14159265358979 / Around;
		const double TubeRadius = FArena::CellSize / 2.0 / FMath::Sin(Angle / 2.0);
		const auto Corner = [&](int32 I, int32 J)
		{
			return FVector(TubeRadius * FMath::Cos(I * Angle), TubeRadius * FMath::Sin(I * Angle), (J - Across / 2.0) * FArena::CellSize);
		};
		for (int32 J = 0; J < Across; ++J)
		{
			for (int32 I = 0; I < Around; ++I)
			{
				Quads.Add(FArenaQuad{ { Corner(I, J), Corner(I + 1, J), Corner(I + 1, J + 1), Corner(I, J + 1) } });
			}
		}
	}

	constexpr int32 PitSide = 7;

	void AddPit(TArray<FArenaQuad>& Quads)
	{
		const auto Corner = [](int32 I, int32 J)
		{
			return FVector((I - PitSide / 2.0) * FArena::CellSize, (J - PitSide / 2.0) * FArena::CellSize, 0.0);
		};
		for (int32 J = 0; J < PitSide; ++J)
		{
			for (int32 I = 0; I < PitSide; ++I)
			{
				Quads.Add(FArenaQuad{ { Corner(I, J), Corner(I + 1, J), Corner(I + 1, J + 1), Corner(I, J + 1) } });
			}
		}
	}
}

const TCHAR* FArena::Name(EArenaShape InShape)
{
	switch (InShape)
	{
	case EArenaShape::Tube: return TEXT("Труба");
	case EArenaShape::Pit: return TEXT("Ступенчатая яма");
	default: return TEXT("Короб");
	}
}

void FArena::Build(EArenaShape InShape)
{
	Shape = InShape;
	Cells.SetNum(0);
	Radius = 1.0;

	TArray<FArenaQuad> Quads;
	TArray<int32> Faces;
	switch (Shape)
	{
	case EArenaShape::Box: AddBox(Quads, Faces); break;
	case EArenaShape::Tube: AddTube(Quads); break;
	case EArenaShape::Pit: AddPit(Quads); break;
	}

	TArray<TArray<int32>> EdgeLinks;
	TArray<TArray<int32>> CornerLinks;
	EdgeLinks.SetNum(Quads.Num());
	CornerLinks.SetNum(Quads.Num());
	for (int32 Index = 0; Index < Quads.Num(); ++Index)
	{
		const FArenaQuad& Quad = Quads[Index];
		FArenaCell Cell;
		Cell.Position = (Quad.Corners[0] + Quad.Corners[1] + Quad.Corners[2] + Quad.Corners[3]) * 0.25;
		Cell.Tangent = (Quad.Corners[1] - Quad.Corners[0]).GetSafeNormal();
		Cell.Normal = FVector::CrossProduct(Cell.Tangent, Quad.Corners[3] - Quad.Corners[0]).GetSafeNormal();
		Cell.Width = (Quad.Corners[1] - Quad.Corners[0]).Size();
		Cell.Length = (Quad.Corners[3] - Quad.Corners[0]).Size();
		Cell.Face = Faces.IsValidIndex(Index) ? Faces[Index] : 0;
		if (Shape != EArenaShape::Pit && FVector::DotProduct(Cell.Normal, Shape == EArenaShape::Tube ? FVector(Cell.Position.X, Cell.Position.Y, 0.0) : Cell.Position) > 0.0)
		{
			Cell.Normal = Cell.Normal * -1.0;
		}
		if (Shape == EArenaShape::Pit)
		{
			constexpr double TierHeight = 45.0;
			const int32 I = Index % PitSide;
			const int32 J = Index / PitSide;
			Cell.Height = PitSide / 2 - FMath::Min(FMath::Min(I, PitSide - 1 - I), FMath::Min(J, PitSide - 1 - J));
			Cell.Thickness = TierHeight * (Cell.Height + 1);
			Cell.Position = Cell.Position + Cell.Normal * (TierHeight * Cell.Height);
		}

		for (int32 Other = 0; Other < Quads.Num(); ++Other)
		{
			if (Other == Index)
			{
				continue;
			}
			bool bTouches = false;
			for (int32 A = 0; A < 4; ++A)
			{
				for (int32 B = 0; B < 4; ++B)
				{
					if (SameEdge(Quad, A, Quads[Other], B))
					{
						Cell.Next[A] = Other;
						EdgeLinks[Index].Add(Other);
					}
					bTouches |= SamePoint(Quad.Corners[A], Quads[Other].Corners[B]);
				}
			}
			if (bTouches)
			{
				CornerLinks[Index].Add(Other);
			}
		}
		Radius = FMath::Max(Radius, Cell.Position.Size());
		Cells.Add(Cell);
	}
	Measure(EdgeLinks, Steps);
	Measure(CornerLinks, AreaSteps);
}

int32 FArena::Ahead(int32 From, int32 To) const
{
	for (int32 Edge = 0; Edge < 4; ++Edge)
	{
		if (Cells[To].Next[Edge] == From)
		{
			return Cells[To].Next[(Edge + 2) % 4];
		}
	}
	return INDEX_NONE;
}
