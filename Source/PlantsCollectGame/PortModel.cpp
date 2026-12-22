#include "PortModel.h"

// Named, because the engine may glue several .cpp files together.
namespace PortModelParts
{
	const FLinearColor Metal(0.035f, 0.04f, 0.07f);
	const FLinearColor LightMetal(0.08f, 0.09f, 0.14f);
	const FLinearColor Pink(1.f, 0.05f, 0.45f);
	const FLinearColor Cyan(0.02f, 0.7f, 1.f);
	const FLinearColor Amber(1.f, 0.45f, 0.03f);
	const FLinearColor EyeWhite(0.75f, 0.75f, 0.7f);
	const FLinearColor Dark(0.008f, 0.008f, 0.012f);

	constexpr double PirateSize = 0.68;

	struct FPortBuilder
	{
		TArray<FPortPart> Parts;
		EPortGroup Group = EPortGroup::Fixed;

		void Add(EModelShape Shape, const FVector& Center, const FVector& Size, const FLinearColor& Color, bool bGlow = false,
			const FVector& Up = FVector::UpVector, const FVector& Forward = FVector::ForwardVector)
		{
			FPortPart Item;
			Item.Part.Shape = Shape;
			Item.Part.Center = Center;
			Item.Part.Size = Size;
			Item.Part.Up = Up;
			Item.Part.Forward = Forward;
			Item.Part.Color = Color;
			Item.Group = Group;
			Item.bGlow = bGlow;
			Parts.Add(Item);
		}

		/** Direction from the arena: 0 is straight behind it, positive angles go right. */
		static FVector Around(double Degrees)
		{
			const double Angle = FMath::DegreesToRadians(Degrees);
			return FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.0);
		}

		/** Point far behind the port that is seen at the given place of the screen, both in arena units. */
		static FVector Sky(double Depth, double Right, double Up)
		{
			const double Pitch = FMath::DegreesToRadians(PortModel::ViewPitch);
			return FVector(Depth, Right, (Up - Depth * FMath::Sin(Pitch)) / FMath::Cos(Pitch));
		}

		/** Ring or arc of straight boxes. */
		void Arc(double Radius, double Height, double From, double To, int32 Count, double Deep, double Tall, const FLinearColor& Color, bool bGlow)
		{
			const double Step = (To - From) / Count;
			const double Length = 2.0 * Radius * FMath::Sin(FMath::DegreesToRadians(Step / 2.0)) * 1.04;
			for (int32 Index = 0; Index < Count; ++Index)
			{
				const FVector Out = Around(From + Step * (Index + 0.5));
				Add(EModelShape::Cube, Out * Radius + FVector(0.0, 0.0, Height), FVector(Deep, Length, Tall), Color, bGlow, FVector::UpVector, Out);
			}
		}

		void Pirate(const FVector& Place, const FVector& Out, int32 Look)
		{
			const FLinearColor Skins[] = {
				FLinearColor(0.12f, 0.3f, 0.08f), FLinearColor(0.32f, 0.12f, 0.06f), FLinearColor(0.09f, 0.18f, 0.4f),
				FLinearColor(0.3f, 0.07f, 0.28f), FLinearColor(0.35f, 0.25f, 0.06f)
			};
			const FLinearColor Clothes[] = {
				FLinearColor(0.2f, 0.02f, 0.03f), FLinearColor(0.04f, 0.05f, 0.14f), FLinearColor(0.12f, 0.08f, 0.03f), FLinearColor(0.06f, 0.1f, 0.09f)
			};
			const FLinearColor& Skin = Skins[Look % 5];
			const FVector Side(-Out.Y, Out.X, 0.0);
			const auto At = [&](double Toward, double Right, double Height)
			{
				return Place + (Side * Right - Out * Toward + FVector(0.0, 0.0, Height)) * PirateSize;
			};

			Add(EModelShape::Sphere, At(0, 0, 8), FVector(15, 17, 20) * PirateSize, Clothes[Look % 4], false, FVector::UpVector, Out);
			Add(EModelShape::Sphere, At(1, 0, 22), FVector(13, 14, 13) * PirateSize, Skin);
			if (Look % 3 == 0)
			{
				// A cyclops.
				Add(EModelShape::Sphere, At(6, 0, 23), FVector(5, 6, 6) * PirateSize, EyeWhite);
				Add(EModelShape::Sphere, At(8.5, 0, 22.5), FVector(2.5, 2.5, 3) * PirateSize, Dark);
			}
			else
			{
				Add(EModelShape::Sphere, At(6, 3, 23), FVector(4, 4, 4.5) * PirateSize, EyeWhite);
				// The second eye may be covered with a patch.
				Add(EModelShape::Sphere, At(6, -3, 23), FVector(4, 4.5, 4.5) * PirateSize, Look % 3 == 1 ? Dark : EyeWhite);
			}
			if (Look % 4 == 1)
			{
				// Cocked hat.
				Add(EModelShape::Sphere, At(0, 0, 28), FVector(12, 24, 5) * PirateSize, Dark, false, FVector::UpVector, Out);
				Add(EModelShape::Sphere, At(0, 0, 31), FVector(9, 11, 8) * PirateSize, Dark);
			}
			else if (Look % 4 == 2)
			{
				// Bandana.
				Add(EModelShape::Sphere, At(0, 0, 26), FVector(14, 15, 8) * PirateSize, FLinearColor(0.35f, 0.02f, 0.03f));
			}
			else if (Look % 4 == 3)
			{
				// Horns.
				Add(EModelShape::Cone, At(0, 6, 31), FVector(4, 4, 10) * PirateSize, EyeWhite, false, FVector(0, 0, 1) + Side * 0.5, Out);
				Add(EModelShape::Cone, At(0, -6, 31), FVector(4, 4, 10) * PirateSize, EyeWhite, false, FVector(0, 0, 1) - Side * 0.5, Out);
			}
			if (Look % 5 < 2)
			{
				// A raised arm.
				const double Hand = Look % 2 == 0 ? 1.0 : -1.0;
				Add(EModelShape::Cylinder, At(2, Hand * 11, 17), FVector(4, 4, 16) * PirateSize, Skin, false, FVector(0, 0, 1) + Side * (0.4 * Hand), Out);
				Add(EModelShape::Sphere, At(2, Hand * 14.5, 26), FVector(6, 6, 6) * PirateSize, Skin);
			}
		}

		/** The nose looks to the right if Way is 1 and to the left if it is -1. */
		void Ship(const FVector& Center, double Size, double Way, const FLinearColor& Hull, const FLinearColor& Light)
		{
			const FVector Nose(0.0, Way, 0.0);
			const auto At = [&](double Along, double Deep, double Height)
			{
				return Center + FVector(Deep, Way * Along, Height) * Size;
			};
			Add(EModelShape::Sphere, At(0, 0, 0), FVector(1.0, 0.7, 0.55) * (60.0 * Size), Hull, false, FVector::UpVector, Nose);
			Add(EModelShape::Cone, At(38, 0, 0), FVector(26, 22, 40) * Size, Hull, false, Nose, FVector::ForwardVector);
			Add(EModelShape::Sphere, At(10, -8, 14), FVector(26, 18, 14) * Size, Light, true, FVector::UpVector, Nose);
			Add(EModelShape::Cube, At(-24, 0, 18), FVector(20, 4, 34) * Size, Hull, false, FVector(0, -0.5 * Way, 1), Nose);
			// Mast with a sail: these are pirates after all.
			Add(EModelShape::Cylinder, At(-4, 0, 30), FVector(3, 3, 44) * Size, LightMetal);
			Add(EModelShape::Cube, At(-6, 0, 38), FVector(2, 30, 24) * Size, FLinearColor(0.16f, 0.02f, 0.05f));
			for (int32 Engine = -1; Engine <= 1; Engine += 2)
			{
				Add(EModelShape::Cylinder, At(-30, -10, Engine * 9), FVector(12, 12, 16) * Size, LightMetal, false, Nose, FVector::ForwardVector);
				Add(EModelShape::Cone, At(-50, -10, Engine * 9), FVector(9, 9, 26) * Size, Amber, true, Nose * -1.0, FVector::ForwardVector);
			}
		}

		/** Neon skull turned to the viewer. */
		void SkullSign(const FVector& Center, double Size)
		{
			const auto At = [&](double Near, double Right, double Height)
			{
				return Center + FVector(-Near, Right, Height) * Size;
			};
			Add(EModelShape::Cube, At(-4, 0, 0), FVector(4, 74, 66) * Size, Metal);
			for (int32 Bone = -1; Bone <= 1; Bone += 2)
			{
				Add(EModelShape::Cube, At(0, 0, -10), FVector(2, 5, 62) * Size, Cyan, true, FVector(0, Bone, 0.6));
				for (int32 End = -1; End <= 1; End += 2)
				{
					Add(EModelShape::Sphere, At(0, Bone * End * 27, -10 + End * 16), FVector(3, 9, 9) * Size, Cyan, true);
				}
			}
			Add(EModelShape::Sphere, At(5, 0, 6), FVector(5, 36, 34) * Size, Pink, true);
			Add(EModelShape::Cube, At(5, 0, -12), FVector(5, 20, 12) * Size, Pink, true);
			for (int32 Side = -1; Side <= 1; Side += 2)
			{
				Add(EModelShape::Sphere, At(9, Side * 8, 5), FVector(5, 10, 11) * Size, Dark);
			}
			Add(EModelShape::Cone, At(9, 0, -4), FVector(4, 6, 7) * Size, Dark);
			for (int32 Tooth = -1; Tooth <= 1; ++Tooth)
			{
				Add(EModelShape::Cube, At(9, Tooth * 6, -14), FVector(3, 1.5, 8) * Size, Dark);
			}
		}

		void Stall(const FVector& Place, const FLinearColor& Cloth, const FLinearColor& Lamp)
		{
			const auto At = [&](double Near, double Right, double Height)
			{
				return Place + FVector(-Near, Right, Height);
			};
			Add(EModelShape::Cube, At(8, 0, 8), FVector(16, 50, 16), FLinearColor(0.12f, 0.06f, 0.025f));
			for (int32 Side = -1; Side <= 1; Side += 2)
			{
				Add(EModelShape::Cylinder, At(12, Side * 23, 22), FVector(3, 3, 44), LightMetal);
			}
			for (int32 Strip = -2; Strip <= 2; ++Strip)
			{
				Add(EModelShape::Cube, At(8, Strip * 11, 45), FVector(28, 11, 3), Strip % 2 == 0 ? Cloth : FLinearColor(0.3f, 0.28f, 0.24f), false, FVector(-0.4, 0, 1));
			}
			// Seeds for sale.
			for (int32 Jar = -1; Jar <= 1; ++Jar)
			{
				Add(EModelShape::Sphere, At(10, Jar * 14, 20), FVector(8, 8, 9), Jar == 0 ? Amber : Lamp, true);
			}
		}
	};
}

TArray<FPortPart> PortModel::Build()
{
	using namespace PortModelParts;
	FPortBuilder Port;
	constexpr double Floor = -135.0;
	constexpr double Side = 84.0;	// The stands go around by this angle.

	// Floor and the projector that holds the arena in the air.
	Port.Add(EModelShape::Cylinder, FVector(0, 0, Floor - 10), FVector(900, 900, 10), Metal);
	Port.Add(EModelShape::Cylinder, FVector(0, 0, Floor), FVector(230, 230, 12), LightMetal);
	Port.Arc(112.0, Floor + 8, 0.0, 360.0, 32, 5.0, 3.0, Cyan, true);
	Port.Arc(70.0, Floor + 8, 0.0, 360.0, 24, 3.0, 2.0, Pink, true);

	// Stands with the crowd.
	for (int32 Row = 0; Row < 3; ++Row)
	{
		const double Radius = 215.0 + 26.0 * Row;
		const double Height = Floor + 14.0 + 19.0 * Row;
		Port.Group = EPortGroup::Fixed;
		Port.Arc(Radius, Height - 10.0, -Side, Side, 18, 28.0, 20.0, Row % 2 == 0 ? LightMetal : Metal, false);
		Port.Arc(Radius - 14.5, Height - 1.5, -Side, Side, 18, 1.0, 1.3, Row == 1 ? Pink : Cyan, true);
		const int32 Seats = 16 + Row;
		for (int32 Seat = 0; Seat < Seats; ++Seat)
		{
			const int32 Look = Seat * 7 + Row * 5;
			const FVector Out = FPortBuilder::Around(-Side + 2.0 * Side * (Seat + 0.5) / Seats);
			Port.Group = static_cast<EPortGroup>(static_cast<int32>(EPortGroup::CrowdA) + Look % 3);
			Port.Pirate(Out * Radius + FVector(0.0, 0.0, Height), Out, Look);
		}
	}

	// Pylons behind the stands.
	Port.Group = EPortGroup::Fixed;
	for (int32 Pylon = 0; Pylon < 8; ++Pylon)
	{
		const FVector Out = FPortBuilder::Around(-Side + 2.0 * Side * Pylon / 7);
		const FVector Foot = Out * 300.0 + FVector(0.0, 0.0, Floor);
		Port.Add(EModelShape::Cube, Foot + FVector(0, 0, 80), FVector(11, 11, 160), LightMetal, false, FVector::UpVector, Out);
		Port.Add(EModelShape::Cube, Foot - Out * 6.0 + FVector(0, 0, 95), FVector(1, 2.5, 110), Pylon % 2 == 0 ? Pink : Cyan, true, FVector::UpVector, Out);
		Port.Add(EModelShape::Sphere, Foot + FVector(0, 0, 166), FVector(13, 13, 13), Amber, true);
	}

	// Black market at the sides.
	Port.Stall(FVector(60, -165, Floor), FLinearColor(0.3f, 0.02f, 0.08f), Cyan);
	Port.Stall(FVector(60, 165, Floor), FLinearColor(0.03f, 0.1f, 0.3f), Pink);

	Port.SkullSign(FPortBuilder::Sky(420.0, -92.0, 62.0), 0.6);

	// A planet with a ring, seen through the open roof.
	const FVector Planet = FPortBuilder::Sky(1500.0, 78.0, 84.0);
	Port.Add(EModelShape::Sphere, Planet, FVector(62, 62, 62), FLinearColor(0.2f, 0.05f, 0.22f));
	Port.Add(EModelShape::Cylinder, Planet, FVector(108, 108, 1), FLinearColor(0.25f, 0.15f, 0.1f), false, FVector(-0.35, 0.3, 1));
	Port.Add(EModelShape::Sphere, FPortBuilder::Sky(1400.0, -30.0, 175.0), FVector(26, 26, 26), FLinearColor(0.12f, 0.16f, 0.2f));

	Port.Group = EPortGroup::ShipNear;
	Port.Ship(FPortBuilder::Sky(700.0, 0.0, 80.0), 0.42, 1.0, FLinearColor(0.12f, 0.1f, 0.16f), Cyan);
	Port.Group = EPortGroup::ShipFar;
	Port.Ship(FPortBuilder::Sky(1000.0, 0.0, 118.0), 0.3, -1.0, FLinearColor(0.16f, 0.09f, 0.05f), Pink);

	// The port stays in the dark, so that the arena is the brightest place on the screen.
	for (FPortPart& Item : Port.Parts)
	{
		const float Shade = Item.bGlow ? 0.55f : 0.5f;
		FLinearColor& Color = Item.Part.Color;
		Color = FLinearColor(Color.R * Shade, Color.G * Shade, Color.B * Shade);
	}
	return Port.Parts;
}
