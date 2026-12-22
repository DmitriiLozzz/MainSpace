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

	void AddCubeFaces(TArray<FArenaQuad>& Quads, TArray<int32>& Faces)
	{
		constexpr int32 Side = 3;
		constexpr double Half = Side * FArena::CellSize / 2.0;
		const FVector Normals[6] = { FVector(1, 0, 0), FVector(-1, 0, 0), FVector(0, 1, 0), FVector(0, -1, 0), FVector(0, 0, 1), FVector(0, 0, -1) };
		for (int32 Face = 0; Face < 6; ++Face)
		{
			const FVector Normal = Normals[Face];
			const FVector U(Normal.Y, Normal.Z, Normal.X);
			const FVector V = FVector::CrossProduct(Normal, U);
			const auto Corner = [&](int32 I, int32 J)
			{
				return Normal * Half + U * (I * FArena::CellSize - Half) + V * (J * FArena::CellSize - Half);
			};
			for (int32 J = 0; J < Side; ++J)
			{
				for (int32 I = 0; I < Side; ++I)
				{
					Quads.Add(FArenaQuad{ { Corner(I, J), Corner(I + 1, J), Corner(I + 1, J + 1), Corner(I, J + 1) } });
					Faces.Add(Face);
				}
			}
		}
	}

	void AddRing(TArray<FArenaQuad>& Quads)
	{
		constexpr int32 Around = 11;
		constexpr int32 Across = 4;
		const double Angle = 2.0 * 3.14159265358979 / Around;
		const double RingRadius = FArena::CellSize / 2.0 / FMath::Sin(Angle / 2.0);
		const auto Corner = [&](int32 I, int32 J)
		{
			return FVector(RingRadius * FMath::Cos(I * Angle), RingRadius * FMath::Sin(I * Angle), (J - Across / 2.0) * FArena::CellSize);
		};
		for (int32 J = 0; J < Across; ++J)
		{
			for (int32 I = 0; I < Around; ++I)
			{
				Quads.Add(FArenaQuad{ { Corner(I, J), Corner(I + 1, J), Corner(I + 1, J + 1), Corner(I, J + 1) } });
			}
		}
	}

	constexpr int32 PyramidSide = 7;

	void AddPyramid(TArray<FArenaQuad>& Quads)
	{
		const auto Corner = [](int32 I, int32 J)
		{
			return FVector((I - PyramidSide / 2.0) * FArena::CellSize, (J - PyramidSide / 2.0) * FArena::CellSize, 0.0);
		};
		for (int32 J = 0; J < PyramidSide; ++J)
		{
			for (int32 I = 0; I < PyramidSide; ++I)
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
	case EArenaShape::Ring: return TEXT("Кольцо");
	case EArenaShape::Pyramid: return TEXT("Пирамида");
	default: return TEXT("Куб");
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
	case EArenaShape::Cube: AddCubeFaces(Quads, Faces); break;
	case EArenaShape::Ring: AddRing(Quads); break;
	case EArenaShape::Pyramid: AddPyramid(Quads); break;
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
		if (Shape == EArenaShape::Pyramid)
		{
			constexpr double TierHeight = 45.0;
			const int32 I = Index % PyramidSide;
			const int32 J = Index / PyramidSide;
			Cell.Height = FMath::Min(FMath::Min(I, PyramidSide - 1 - I), FMath::Min(J, PyramidSide - 1 - J));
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
