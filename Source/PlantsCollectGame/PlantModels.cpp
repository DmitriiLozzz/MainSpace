#include "PlantModels.h"

// Named, because the engine may glue several .cpp files together.
namespace PlantModelParts
{
	const FLinearColor Leaf(0.06f, 0.32f, 0.05f);
	const FLinearColor LightLeaf(0.2f, 0.5f, 0.06f);
	const FLinearColor White(0.9f, 0.9f, 0.9f);
	const FLinearColor Black(0.01f, 0.01f, 0.015f);
	const FLinearColor Gold(0.95f, 0.55f, 0.03f);
	const FLinearColor Red(0.75f, 0.02f, 0.02f);

	/** Small vocabulary for describing plants. */
	struct FModelBuilder
	{
		TArray<FModelPart> Parts;
		bool bHead = false;

		void Add(EModelShape Shape, const FVector& Center, const FVector& Size, const FLinearColor& Color,
			const FVector& Up = FVector::UpVector, const FVector& Forward = FVector::ForwardVector)
		{
			FModelPart Part;
			Part.Shape = Shape;
			Part.Center = Center;
			Part.Size = Size;
			Part.Color = Color;
			Part.Up = Up;
			Part.Forward = Forward;
			Part.bHead = bHead;
			Parts.Add(Part);
		}

		void Ball(const FVector& Center, const FVector& Size, const FLinearColor& Color)
		{
			Add(EModelShape::Sphere, Center, Size, Color);
		}

		void Stem(double Height, double Width, const FLinearColor& Color)
		{
			Add(EModelShape::Cylinder, FVector(0.0, 0.0, Height / 2.0), FVector(Width, Width, Height), Color);
		}

		/** Cone or cylinder growing from a point in a direction. */
		void Grow(EModelShape Shape, const FVector& From, const FVector& Direction, double Length, double Width, const FLinearColor& Color)
		{
			const FVector Way = Direction.GetSafeNormal();
			const FVector Side = FMath::Abs(Way.X) > 0.9 ? FVector::UpVector : FVector::ForwardVector;
			Add(Shape, From + Way * (Length / 2.0), FVector(Width, Width, Length), Color, Way, Side);
		}

		void Spike(const FVector& From, const FVector& Direction, double Length, double Width, const FLinearColor& Color)
		{
			Grow(EModelShape::Cone, From, Direction, Length, Width, Color);
		}

		/** Flat leaf starting at a point, going out at an angle around the vertical and rising by Pitch degrees. */
		void Petal(const FVector& From, double YawDegrees, double PitchDegrees, double Length, double Width, const FLinearColor& Color)
		{
			const double Yaw = FMath::DegreesToRadians(YawDegrees);
			const double Pitch = FMath::DegreesToRadians(PitchDegrees);
			const FVector Flat(FMath::Cos(Yaw), FMath::Sin(Yaw), 0.0);
			const FVector Out = Flat * FMath::Cos(Pitch) + FVector::UpVector * FMath::Sin(Pitch);
			const FVector Up = FVector::UpVector * FMath::Cos(Pitch) - Flat * FMath::Sin(Pitch);
			Add(EModelShape::Sphere, From + Out * (Length / 2.0), FVector(Length, Width, 6.0), Color, Up, Out);
		}

		void Petals(int32 Count, const FVector& From, double YawOffset, double Pitch, double Length, double Width, const FLinearColor& Color)
		{
			for (int32 Index = 0; Index < Count; ++Index)
			{
				Petal(From, YawOffset + 360.0 * Index / Count, Pitch, Length, Width, Color);
			}
		}

		/** Fan of petals behind the face, which stays open. */
		void BackPetals(int32 Count, const FVector& From, double Pitch, double Length, double Width, const FLinearColor& Color)
		{
			for (int32 Index = 0; Index < Count; ++Index)
			{
				Petal(From, 65.0 + 230.0 * Index / (Count - 1), Pitch, Length, Width, Color);
			}
		}

		/** Flower turned to the viewer in front: petals around the X axis. */
		void FacingPetals(int32 Count, const FVector& Center, double Offset, double Radius, double Length, double Width, const FLinearColor& Color)
		{
			for (int32 Index = 0; Index < Count; ++Index)
			{
				const double Angle = FMath::DegreesToRadians(Offset + 360.0 * Index / Count);
				const FVector Out(0.0, FMath::Sin(Angle), FMath::Cos(Angle));
				Add(EModelShape::Sphere, Center + Out * Radius, FVector(Length, Width, 8.0), Color, FVector::ForwardVector, Out);
			}
		}

		void Eyes(double X, double Z, double Spread, double Size, const FLinearColor& Pupil = Black)
		{
			for (int32 Side = -1; Side <= 1; Side += 2)
			{
				Ball(FVector(X, Side * Spread, Z), FVector(Size * 0.7, Size, Size * 1.15), White);
				Ball(FVector(X + Size * 0.28, Side * Spread * 0.92, Z), FVector(Size * 0.4, Size * 0.5, Size * 0.6), Pupil);
			}
		}

		/** Two toothed jaws opened forward. */
		void Jaws(const FVector& Center, double Size, double Opening, const FLinearColor& Outside, const FLinearColor& Inside)
		{
			for (int32 Side = -1; Side <= 1; Side += 2)
			{
				const double Angle = FMath::DegreesToRadians(Opening * Side);
				const FVector Out(FMath::Cos(Angle), 0.0, FMath::Sin(Angle));
				const FVector Up(-FMath::Sin(Angle), 0.0, FMath::Cos(Angle));
				const FVector Middle = Center + Out * (Size * 0.42) + Up * (Size * 0.07 * Side);
				Add(EModelShape::Sphere, Middle, FVector(Size, Size * 0.8, Size * 0.34), Outside, Up, Out);
				Add(EModelShape::Sphere, Middle - Up * (Size * 0.05 * Side), FVector(Size * 0.9, Size * 0.7, Size * 0.3), Inside, Up, Out);
				for (int32 Tooth = -2; Tooth <= 2; ++Tooth)
				{
					const double Turn = Tooth * 0.5;
					const FVector Place = Middle + Out * (Size * 0.42 * FMath::Cos(Turn)) + FVector(0.0, Size * 0.36 * FMath::Sin(Turn), 0.0);
					Spike(Place, Up * -Side, Size * 0.24, Size * 0.1, White);
				}
			}
		}
	};

	void BuildSpecies(FModelBuilder& Model, int32 Species)
	{
		const FVector Center = FVector::ZeroVector;
		switch (Species)
		{
		case 0: // Spiketail: an armoured bulb with a thorny tail.
			Model.Ball(FVector(2, 0, 30), FVector(56, 50, 46), FLinearColor(0.3f, 0.16f, 0.05f));
			Model.Ball(FVector(8, 0, 26), FVector(48, 42, 36), FLinearColor(0.55f, 0.36f, 0.14f));
			for (int32 Index = 0; Index < 5; ++Index)
			{
				const double Angle = 0.95 + Index * 0.38;
				Model.Spike(FVector(2.0 + 22.0 * FMath::Cos(Angle), 0.0, 30.0 + 18.0 * FMath::Sin(Angle)), FVector(FMath::Cos(Angle), 0.0, FMath::Sin(Angle)), 24.0, 12.0, LightLeaf);
			}
			Model.Grow(EModelShape::Cylinder, FVector(-20, 0, 28), FVector(-1, 0, 0.7), 30.0, 13.0, FLinearColor(0.3f, 0.16f, 0.05f));
			Model.bHead = true;
			Model.Ball(FVector(-44, 0, 50), FVector(20, 20, 20), LightLeaf);
			Model.Spike(FVector(-44, 0, 50), FVector(-0.4, 0, 1), 32.0, 12.0, Red);
			Model.Spike(FVector(-44, 0, 50), FVector(-0.4, 1, 0.3), 26.0, 11.0, Red);
			Model.Spike(FVector(-44, 0, 50), FVector(-0.4, -1, 0.3), 26.0, 11.0, Red);
			Model.bHead = false;
			Model.Eyes(28.0, 34.0, 10.0, 12.0);
			break;
		case 1: // Moon poppy.
			Model.Stem(62.0, 7.0, Leaf);
			Model.Petals(2, FVector(0, 0, 18), 90.0, 25.0, 34.0, 13.0, Leaf);
			Model.bHead = true;
			Model.FacingPetals(6, FVector(-2, 0, 72), 0.0, 20.0, 32.0, 26.0, FLinearColor(0.28f, 0.05f, 0.55f));
			Model.FacingPetals(6, FVector(3, 0, 72), 30.0, 14.0, 24.0, 18.0, FLinearColor(0.5f, 0.25f, 0.85f));
			Model.Ball(FVector(6, 0, 72), FVector(18, 26, 26), FLinearColor(0.85f, 0.85f, 0.65f));
			Model.Eyes(14.0, 74.0, 6.5, 8.0);
			break;
		case 2: // Thunder turnip.
			Model.Ball(FVector(0, 0, 32), FVector(58, 58, 50), FLinearColor(0.8f, 0.75f, 0.7f));
			Model.Ball(FVector(0, 0, 40), FVector(59, 59, 40), FLinearColor(0.4f, 0.06f, 0.4f));
			Model.bHead = true;
			Model.Petals(5, FVector(0, 0, 54), 0.0, 62.0, 44.0, 16.0, LightLeaf);
			Model.Spike(FVector(0, 0, 54), FVector::UpVector, 50.0, 12.0, Leaf);
			Model.bHead = false;
			for (int32 Side = -1; Side <= 1; Side += 2)
			{
				Model.Grow(EModelShape::Cube, FVector(4, Side * 34, 34), FVector(0.2, Side * 0.6, 1), 22.0, 7.0, Gold);
				Model.Grow(EModelShape::Cube, FVector(8, Side * 46, 52), FVector(0.2, Side * -0.7, 1), 20.0, 6.0, Gold);
				Model.Spike(FVector(12, Side * 32, 68), FVector(0.2, Side * 0.6, 1), 24.0, 8.0, Gold);
			}
			Model.Eyes(27.0, 34.0, 11.0, 12.0);
			break;
		case 3: // Boxing cactus.
			Model.Stem(62.0, 38.0, FLinearColor(0.08f, 0.4f, 0.12f));
			Model.Ball(FVector(0, 0, 62), FVector(38, 38, 36), FLinearColor(0.08f, 0.4f, 0.12f));
			Model.Add(EModelShape::Cylinder, FVector(0, 0, 68), FVector(40, 40, 8), Red);
			for (int32 Index = 0; Index < 6; ++Index)
			{
				const double Angle = 1.2 + Index * 0.78;
				Model.Spike(FVector(18.0 * FMath::Cos(Angle), 18.0 * FMath::Sin(Angle), 18.0 + 8.0 * (Index % 4)), FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.2), 11.0, 4.0, White);
			}
			Model.bHead = true;
			for (int32 Side = -1; Side <= 1; Side += 2)
			{
				Model.Grow(EModelShape::Cylinder, FVector(0, Side * 16, 38), FVector(0.5, Side * 1.0, 0.1), 22.0, 13.0, FLinearColor(0.08f, 0.4f, 0.12f));
				Model.Grow(EModelShape::Cylinder, FVector(10, Side * 34, 40), FVector(1, Side * -0.1, 0.3), 16.0, 12.0, White);
				Model.Ball(FVector(33.0 + Side * 5.0, Side * 32, 48), FVector(28, 26, 26), Red);
			}
			Model.bHead = false;
			Model.Eyes(18.0, 54.0, 8.0, 10.0);
			break;
		case 4: // Sleepy fern.
			Model.Ball(FVector(0, 0, 18), FVector(42, 42, 36), FLinearColor(0.12f, 0.2f, 0.16f));
			Model.bHead = true;
			for (int32 Index = 0; Index < 6; ++Index)
			{
				// Fronds rise, their tips droop.
				const double Yaw = 60.0 + 48.0 * Index;
				const double Angle = FMath::DegreesToRadians(Yaw);
				Model.Petal(FVector(0, 0, 24), Yaw, 55.0, 46.0, 14.0, FLinearColor(0.05f, 0.3f, 0.2f));
				Model.Petal(FVector(26.0 * FMath::Cos(Angle), 26.0 * FMath::Sin(Angle), 62.0), Yaw, -30.0, 32.0, 11.0, FLinearColor(0.12f, 0.48f, 0.32f));
			}
			Model.bHead = false;
			Model.Eyes(18.0, 22.0, 8.0, 11.0);
			// Heavy eyelids.
			Model.Ball(FVector(19, 8, 27), FVector(12, 13, 8), FLinearColor(0.12f, 0.2f, 0.16f));
			Model.Ball(FVector(19, -8, 27), FVector(12, 13, 8), FLinearColor(0.12f, 0.2f, 0.16f));
			break;
		case 5: // Honey rose.
			Model.Stem(52.0, 7.0, Leaf);
			Model.Petals(3, FVector(0, 0, 16), 60.0, 20.0, 30.0, 14.0, Leaf);
			Model.bHead = true;
			Model.Petals(6, FVector(0, 0, 50), 0.0, 15.0, 38.0, 30.0, FLinearColor(0.75f, 0.3f, 0.02f));
			Model.BackPetals(5, FVector(0, 0, 52), 48.0, 36.0, 26.0, FLinearColor(0.95f, 0.48f, 0.03f));
			Model.Ball(FVector(0, 0, 68), FVector(28, 28, 28), FLinearColor(1.f, 0.65f, 0.1f));
			Model.Ball(FVector(24, 16, 44), FVector(7, 7, 16), Gold);
			Model.Ball(FVector(10, -30, 42), FVector(7, 7, 20), Gold);
			Model.Eyes(12.0, 71.0, 6.0, 8.0);
			break;
		case 6: // Ice garlic.
			Model.Ball(FVector(0, 0, 28), FVector(54, 54, 48), FLinearColor(0.65f, 0.85f, 0.95f));
			Model.Ball(FVector(4, 16, 26), FVector(38, 30, 44), FLinearColor(0.8f, 0.92f, 1.f));
			Model.Ball(FVector(4, -16, 26), FVector(38, 30, 44), FLinearColor(0.8f, 0.92f, 1.f));
			Model.bHead = true;
			Model.Spike(FVector(0, 0, 42), FVector::UpVector, 50.0, 24.0, FLinearColor(0.7f, 0.88f, 1.f));
			Model.bHead = false;
			for (int32 Index = 0; Index < 5; ++Index)
			{
				const double Angle = 1.1 + Index * 1.02;
				Model.Spike(FVector(22.0 * FMath::Cos(Angle), 22.0 * FMath::Sin(Angle), 8.0), FVector(FMath::Cos(Angle), FMath::Sin(Angle), 1.1), 34.0, 12.0, FLinearColor(0.15f, 0.55f, 0.95f));
			}
			Model.Eyes(25.0, 32.0, 9.0, 11.0, FLinearColor(0.02f, 0.1f, 0.4f));
			break;
		case 7: // Fire flower.
			Model.Stem(42.0, 8.0, FLinearColor(0.18f, 0.1f, 0.03f));
			Model.Petals(3, FVector(0, 0, 12), 0.0, 25.0, 28.0, 12.0, Leaf);
			Model.bHead = true;
			Model.Petals(7, FVector(0, 0, 40), 0.0, 12.0, 36.0, 17.0, FLinearColor(0.75f, 0.05f, 0.01f));
			Model.BackPetals(6, FVector(0, 0, 42), 55.0, 46.0, 18.0, FLinearColor(1.f, 0.28f, 0.01f));
			Model.Ball(FVector(0, 0, 56), FVector(28, 28, 28), FLinearColor(1.f, 0.4f, 0.02f));
			Model.Spike(FVector(0, 0, 62), FVector::UpVector, 46.0, 20.0, FLinearColor(1.f, 0.75f, 0.1f));
			Model.Eyes(14.0, 58.0, 6.5, 9.0);
			break;
		case 8: // Bog lily on its pad.
			Model.Add(EModelShape::Cylinder, FVector(0, 0, 14), FVector(82, 82, 6), FLinearColor(0.04f, 0.35f, 0.16f));
			Model.Ball(FVector(-26, 24, 19), FVector(13, 13, 12), LightLeaf);
			Model.bHead = true;
			Model.Petals(8, FVector(0, 0, 18), 0.0, 18.0, 40.0, 19.0, FLinearColor(0.85f, 0.5f, 0.7f));
			Model.BackPetals(6, FVector(0, 0, 20), 50.0, 44.0, 19.0, White);
			Model.Ball(FVector(0, 0, 38), FVector(30, 30, 32), Gold);
			Model.Eyes(13.0, 42.0, 6.5, 9.0);
			break;
		case 9: // Predatory tulip.
			Model.Grow(EModelShape::Cylinder, FVector(0, 0, 4), FVector(-0.35, 0, 1), 34.0, 9.0, Leaf);
			Model.Grow(EModelShape::Cylinder, FVector(-11, 0, 34), FVector(0.4, 0, 1), 28.0, 9.0, Leaf);
			Model.Petals(2, FVector(0, 0, 8), 110.0, 40.0, 40.0, 14.0, LightLeaf);
			Model.bHead = true;
			Model.Jaws(FVector(-10, 0, 66), 56.0, 24.0, FLinearColor(0.7f, 0.02f, 0.12f), FLinearColor(0.2f, 0.f, 0.03f));
			Model.Eyes(6.0, 88.0, 10.0, 10.0);
			break;
		case 10: // Stone moss.
			Model.Add(EModelShape::Cube, FVector(0, 0, 26), FVector(52, 56, 44), FLinearColor(0.22f, 0.23f, 0.25f), FVector(0.12, 0.1, 1), FVector(1, 0.2, 0));
			Model.Add(EModelShape::Cube, FVector(-4, 30, 16), FVector(28, 26, 26), FLinearColor(0.3f, 0.31f, 0.33f), FVector(0.3, 0.1, 1), FVector(1, -0.5, 0));
			Model.Add(EModelShape::Cube, FVector(-2, -31, 14), FVector(26, 24, 22), FLinearColor(0.17f, 0.18f, 0.2f), FVector(-0.2, 0.2, 1), FVector(1, 0.6, 0));
			Model.Ball(FVector(-4, 2, 50), FVector(56, 54, 22), FLinearColor(0.12f, 0.4f, 0.04f));
			Model.Ball(FVector(-2, 31, 29), FVector(26, 25, 13), LightLeaf);
			Model.bHead = true;
			Model.Grow(EModelShape::Cylinder, FVector(-8, 10, 54), FVector(0, 0.2, 1), 20.0, 4.0, LightLeaf);
			Model.Ball(FVector(-8, 14, 76), FVector(11, 11, 11), Gold);
			Model.bHead = false;
			Model.Eyes(28.0, 30.0, 11.0, 11.0);
			break;
		case 11: // Star lotus.
			Model.Stem(28.0, 9.0, FLinearColor(0.03f, 0.25f, 0.3f));
			Model.bHead = true;
			for (int32 Index = 0; Index < 5; ++Index)
			{
				const double Angle = FMath::DegreesToRadians(72.0 * Index);
				const double Between = FMath::DegreesToRadians(72.0 * Index + 36.0);
				Model.Spike(FVector(0, 0, 34), FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.05), 48.0, 24.0, FLinearColor(0.05f, 0.35f, 0.85f));
				if (FMath::Cos(Between) < 0.0)
				{
					Model.Spike(FVector(0, 0, 38), FVector(FMath::Cos(Between), FMath::Sin(Between), 0.9), 54.0, 22.0, FLinearColor(0.35f, 0.75f, 1.f));
				}
			}
			Model.Ball(FVector(0, 0, 50), FVector(30, 30, 30), FLinearColor(1.f, 0.9f, 0.45f));
			Model.Eyes(14.0, 53.0, 6.5, 9.0);
			break;
		case 12: // World tree.
			Model.Stem(58.0, 24.0, FLinearColor(0.2f, 0.09f, 0.03f));
			for (int32 Index = 0; Index < 5; ++Index)
			{
				const double Angle = FMath::DegreesToRadians(36.0 + 72.0 * Index);
				Model.Spike(FVector(6.0 * FMath::Cos(Angle), 6.0 * FMath::Sin(Angle), 16.0), FVector(FMath::Cos(Angle), FMath::Sin(Angle), -0.3), 34.0, 16.0, FLinearColor(0.2f, 0.09f, 0.03f));
			}
			Model.bHead = true;
			Model.Ball(FVector(0, 0, 82), FVector(66, 66, 50), FLinearColor(0.05f, 0.4f, 0.1f));
			Model.Ball(FVector(10, 26, 70), FVector(38, 38, 32), FLinearColor(0.1f, 0.52f, 0.14f));
			Model.Ball(FVector(6, -28, 72), FVector(38, 38, 32), FLinearColor(0.03f, 0.3f, 0.08f));
			Model.Ball(FVector(0, 0, 104), FVector(36, 36, 28), FLinearColor(0.18f, 0.6f, 0.15f));
			Model.Ball(FVector(30, 16, 82), FVector(11, 11, 11), Gold);
			Model.Ball(FVector(26, -22, 86), FVector(11, 11, 11), Gold);
			Model.Ball(FVector(18, 4, 106), FVector(11, 11, 11), Gold);
			Model.bHead = false;
			Model.Eyes(12.0, 40.0, 6.5, 9.0);
			break;
		case 13: // Black orchid.
			Model.Grow(EModelShape::Cylinder, FVector(0, 0, 4), FVector(-0.2, 0, 1), 58.0, 6.0, FLinearColor(0.08f, 0.02f, 0.12f));
			Model.Petals(3, FVector(0, 0, 8), 30.0, 28.0, 40.0, 12.0, FLinearColor(0.05f, 0.1f, 0.06f));
			Model.bHead = true;
			Model.FacingPetals(3, FVector(-8, 0, 72), 0.0, 24.0, 44.0, 18.0, FLinearColor(0.03f, 0.005f, 0.05f));
			Model.FacingPetals(2, FVector(-5, 0, 76), 90.0, 22.0, 40.0, 32.0, FLinearColor(0.1f, 0.01f, 0.16f));
			Model.Ball(FVector(2, 0, 72), FVector(20, 22, 22), FLinearColor(0.75f, 0.02f, 0.45f));
			Model.Petal(FVector(4, 0, 64), 0.0, -35.0, 28.0, 18.0, FLinearColor(0.9f, 0.05f, 0.5f));
			Model.Eyes(10.0, 76.0, 6.0, 7.0, FLinearColor(0.6f, 0.f, 0.3f));
			break;
		case 14: // Dragon root.
			Model.Ball(FVector(-6, 0, 28), FVector(50, 42, 46), FLinearColor(0.5f, 0.05f, 0.02f));
			Model.Ball(FVector(4, 0, 26), FVector(36, 32, 36), FLinearColor(0.9f, 0.45f, 0.1f));
			Model.Grow(EModelShape::Cone, FVector(-22, 0, 20), FVector(-1, 0, 0.25), 40.0, 18.0, FLinearColor(0.5f, 0.05f, 0.02f));
			Model.Petal(FVector(-12, 12, 38), 115.0, 40.0, 52.0, 26.0, FLinearColor(0.85f, 0.25f, 0.02f));
			Model.Petal(FVector(-12, -12, 38), -115.0, 40.0, 52.0, 26.0, FLinearColor(0.85f, 0.25f, 0.02f));
			Model.bHead = true;
			Model.Ball(FVector(12, 0, 64), FVector(38, 32, 30), FLinearColor(0.6f, 0.06f, 0.02f));
			Model.Ball(FVector(30, 0, 58), FVector(26, 22, 17), FLinearColor(0.75f, 0.15f, 0.04f));
			Model.Spike(FVector(4, 10, 74), FVector(-0.6, 0.35, 1), 28.0, 9.0, Gold);
			Model.Spike(FVector(4, -10, 74), FVector(-0.6, -0.35, 1), 28.0, 9.0, Gold);
			Model.Spike(FVector(36, 5, 53), FVector(0.1, 0, -1), 9.0, 5.0, White);
			Model.Spike(FVector(36, -5, 53), FVector(0.1, 0, -1), 9.0, 5.0, White);
			Model.Eyes(22.0, 70.0, 9.0, 9.0);
			break;
		case 15: // Tear of the ocean.
			Model.Petals(6, FVector(0, 0, 10), 0.0, 18.0, 38.0, 16.0, FLinearColor(0.02f, 0.3f, 0.35f));
			Model.bHead = true;
			Model.Ball(FVector(0, 0, 42), FVector(52, 52, 52), FLinearColor(0.02f, 0.22f, 0.8f));
			Model.Spike(FVector(0, 0, 56), FVector::UpVector, 48.0, 40.0, FLinearColor(0.02f, 0.22f, 0.8f));
			Model.Ball(FVector(12, 13, 54), FVector(14, 12, 16), FLinearColor(0.6f, 0.85f, 1.f));
			for (int32 Index = 0; Index < 4; ++Index)
			{
				const double Angle = FMath::DegreesToRadians(45.0 + 90.0 * Index);
				Model.Ball(FVector(40.0 * FMath::Cos(Angle), 40.0 * FMath::Sin(Angle), 44.0 + 14.0 * (Index % 2)), FVector(12, 12, 15), FLinearColor(0.15f, 0.65f, 1.f));
			}
			Model.Eyes(24.0, 40.0, 9.0, 11.0);
			break;
		default: // Weed.
			for (int32 Index = 0; Index < 6; ++Index)
			{
				const double Angle = FMath::DegreesToRadians(60.0 * Index);
				Model.Spike(Center, FVector(FMath::Cos(Angle), FMath::Sin(Angle), 1.3), 46.0, 13.0, Index % 2 == 0 ? Leaf : LightLeaf);
			}
			Model.bHead = true;
			Model.Ball(FVector(0, 0, 28), FVector(30, 30, 30), FLinearColor(0.25f, 0.35f, 0.04f));
			Model.Eyes(14.0, 31.0, 6.5, 9.0, Red);
			break;
		}
	}

	void BuildBoss(FModelBuilder& Model, EBossKind Boss)
	{
		if (Boss == EBossKind::RottenPumpkin)
		{
			for (int32 Index = 0; Index < 6; ++Index)
			{
				const double Angle = FMath::DegreesToRadians(30.0 + 60.0 * Index);
				Model.Ball(FVector(15.0 * FMath::Cos(Angle), 15.0 * FMath::Sin(Angle), 32.0), FVector(46, 46, 54),
					Index % 2 == 0 ? FLinearColor(0.75f, 0.22f, 0.01f) : FLinearColor(0.55f, 0.15f, 0.01f));
			}
			Model.bHead = true;
			Model.Grow(EModelShape::Cylinder, FVector(0, 0, 54), FVector(-0.3, 0.1, 1), 20.0, 10.0, Leaf);
			Model.Petals(3, FVector(0, 0, 57), 60.0, 12.0, 32.0, 16.0, Leaf);
			Model.bHead = false;
			// A crooked glowing grin.
			Model.Ball(FVector(33, 0, 22), FVector(10, 38, 12), Black);
			for (int32 Tooth = -1; Tooth <= 1; ++Tooth)
			{
				Model.Spike(FVector(37, Tooth * 11, 28), FVector(0, 0, -1), 9.0, 8.0, Gold);
			}
			Model.Spike(FVector(33, 12, 34), FVector(0, -0.2, 1), 14.0, 13.0, FLinearColor(1.f, 0.85f, 0.1f));
			Model.Spike(FVector(33, -12, 34), FVector(0, 0.2, 1), 14.0, 13.0, FLinearColor(1.f, 0.85f, 0.1f));
			return;
		}
		if (Boss == EBossKind::HungryMaw)
		{
			Model.Ball(FVector(-8, 0, 16), FVector(56, 56, 34), FLinearColor(0.12f, 0.03f, 0.2f));
			for (int32 Index = 0; Index < 6; ++Index)
			{
				const double Angle = FMath::DegreesToRadians(30.0 + 60.0 * Index);
				Model.Spike(FVector(14.0 * FMath::Cos(Angle), 14.0 * FMath::Sin(Angle), 12.0), FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.25), 38.0, 13.0, FLinearColor(0.25f, 0.06f, 0.35f));
			}
			Model.bHead = true;
			Model.Jaws(FVector(-20, 0, 56), 78.0, 30.0, FLinearColor(0.3f, 0.05f, 0.45f), FLinearColor(0.6f, 0.02f, 0.12f));
			Model.Eyes(6.0, 93.0, 13.0, 12.0, Red);
			return;
		}
		// Weed King.
		Model.Stem(58.0, 30.0, FLinearColor(0.12f, 0.24f, 0.03f));
		for (int32 Index = 0; Index < 7; ++Index)
		{
			const double Angle = FMath::DegreesToRadians(26.0 + 51.4 * Index);
			Model.Spike(FVector(8.0 * FMath::Cos(Angle), 8.0 * FMath::Sin(Angle), 8.0 + 5.0 * (Index % 3)), FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.7), 46.0, 13.0, Index % 2 == 0 ? Leaf : LightLeaf);
		}
		Model.bHead = true;
		Model.Ball(FVector(0, 0, 66), FVector(46, 46, 42), FLinearColor(0.25f, 0.4f, 0.04f));
		Model.Add(EModelShape::Cylinder, FVector(0, 0, 84), FVector(38, 38, 9), Gold);
		for (int32 Index = 0; Index < 6; ++Index)
		{
			const double Angle = FMath::DegreesToRadians(60.0 * Index);
			Model.Spike(FVector(16.0 * FMath::Cos(Angle), 16.0 * FMath::Sin(Angle), 86.0), FVector(FMath::Cos(Angle) * 0.2, FMath::Sin(Angle) * 0.2, 1), 20.0, 10.0, Gold);
		}
		Model.Eyes(20.0, 68.0, 10.0, 12.0, Red);
		Model.Ball(FVector(21, 0, 54), FVector(8, 20, 5), Black);
	}
}

TArray<FModelPart> PlantModels::Build(int32 Species, EBossKind Boss)
{
	PlantModelParts::FModelBuilder Model;
	if (Boss != EBossKind::None)
	{
		PlantModelParts::BuildBoss(Model, Boss);
	}
	else
	{
		PlantModelParts::BuildSpecies(Model, Species);
	}
	return Model.Parts;
}
