#pragma once

#include "CoreMinimal.h"
#include "CabinLayout.h"
#include "PlantModels.h"

/** Where the captain looks. */
enum class ECabinFocus : uint8
{
	Seat,
	Helm,
	Garden,
	Comms
};

/** What a tap in the cabin means. */
struct FCabinPick
{
	ECabinFocus Focus = ECabinFocus::Seat;
	int32 Pot = INDEX_NONE;
};

/** Size and place of a plant in its pot. */
struct FCabinPlantFit
{
	double Scale = 1.0;
	double Shift = 0.0;	// Towards the viewer, away from the back of the rack.
};

/** Cabin math without engine objects. All points are relative to the cabin origin. */
namespace CabinRules
{
	constexpr int32 PotCount = 6;

	/** Windows cover this share of the screen from the bottom. */
	constexpr double PanelShare = 0.5;

	// Free space for a plant above the soil: the rack leaves 60 up and 37.5 between pots.
	constexpr double PlantHeight = 52.0;
	constexpr double PlantHalfWidth = 18.5;
	constexpr double PlantFront = 24.0;
	constexpr double PlantMaxShift = 10.0;	// The roots must stay in the pot.
	constexpr double UpperBack = 13.0;	// The back board is close to the upper pots.
	constexpr double LowerBack = 36.0;
	constexpr double ShelfBack = 9.5;	// The upper shelf hangs right behind the lower plants.
	constexpr double ShelfHeight = 38.0;

	inline const CabinLayout::FView& ViewOf(ECabinFocus Focus)
	{
		switch (Focus)
		{
		case ECabinFocus::Helm: return CabinLayout::HelmView;
		case ECabinFocus::Garden: return CabinLayout::GardenView;
		case ECabinFocus::Comms: return CabinLayout::CommsView;
		default: return CabinLayout::SeatView;
		}
	}

	inline const CabinLayout::FClickBox& BoxOf(ECabinFocus Focus)
	{
		return Focus == ECabinFocus::Garden ? CabinLayout::GardenBox
			: Focus == ECabinFocus::Comms ? CabinLayout::CommsBox
			: CabinLayout::HelmBox;
	}

	/** Pot together with the plant above it: the interface hides the lower pots, but not their plants. */
	inline CabinLayout::FClickBox PotBox(int32 Pot)
	{
		constexpr double Below = 25.0;
		constexpr double Above = 57.0;
		const CabinLayout::FPot& Place = CabinLayout::Pots[Pot];
		CabinLayout::FClickBox Box;
		Box.Center = Place.Soil + FVector(0.0, 0.0, (Above - Below) / 2.0);
		Box.HalfSize = FVector(17.0, 18.5, (Above + Below) / 2.0);
		Box.Yaw = Place.Yaw;
		return Box;
	}

	/** Distance along the ray to a box turned around the vertical, or a negative number for a miss. */
	inline double HitBox(const FVector& Origin, const FVector& Direction, const CabinLayout::FClickBox& Box)
	{
		const double Yaw = FMath::DegreesToRadians(Box.Yaw);
		const double Cos = FMath::Cos(Yaw);
		const double Sin = FMath::Sin(Yaw);
		const FVector Offset = Origin - Box.Center;
		const double Start[3] = { Offset.X * Cos + Offset.Y * Sin, Offset.Y * Cos - Offset.X * Sin, Offset.Z };
		const double Way[3] = { Direction.X * Cos + Direction.Y * Sin, Direction.Y * Cos - Direction.X * Sin, Direction.Z };
		const double Half[3] = { Box.HalfSize.X, Box.HalfSize.Y, Box.HalfSize.Z };

		double Near = 0.0;
		double Far = 1.0e9;
		for (int32 Axis = 0; Axis < 3; ++Axis)
		{
			if (FMath::Abs(Way[Axis]) < 1.0e-9)
			{
				if (FMath::Abs(Start[Axis]) > Half[Axis])
				{
					return -1.0;
				}
				continue;
			}
			const double First = (-Half[Axis] - Start[Axis]) / Way[Axis];
			const double Second = (Half[Axis] - Start[Axis]) / Way[Axis];
			Near = FMath::Max(Near, FMath::Min(First, Second));
			Far = FMath::Min(Far, FMath::Max(First, Second));
		}
		return Near <= Far ? Near : -1.0;
	}

	/** Meaning of a tap while looking at something. A tap past the thing sends the captain back to the seat. */
	inline FCabinPick Pick(ECabinFocus Focus, const FVector& Origin, const FVector& Direction)
	{
		FCabinPick Result;
		double Best = 1.0e9;
		if (Focus == ECabinFocus::Garden)
		{
			for (int32 Pot = 0; Pot < PotCount; ++Pot)
			{
				const double Distance = HitBox(Origin, Direction, PotBox(Pot));
				if (Distance >= 0.0 && Distance < Best)
				{
					Best = Distance;
					Result.Focus = ECabinFocus::Garden;
					Result.Pot = Pot;
				}
			}
			if (Result.Pot != INDEX_NONE)
			{
				return Result;
			}
		}
		for (const ECabinFocus Item : { ECabinFocus::Helm, ECabinFocus::Garden, ECabinFocus::Comms })
		{
			const double Distance = HitBox(Origin, Direction, BoxOf(Item));
			if ((Focus == ECabinFocus::Seat || Focus == Item) && Distance >= 0.0 && Distance < Best)
			{
				Best = Distance;
				Result.Focus = Item;
			}
		}
		return Result;
	}

	/** Horizontal angle for a screen: the picture keeps its height on wide screens until MaxFovH. */
	inline double ScreenFovH(double FovH, double Aspect)
	{
		const double Half = FMath::Tan(FMath::DegreesToRadians(FovH / 2.0)) * FMath::Max(1.0, Aspect / CabinLayout::ReferenceAspect);
		return FMath::Min(CabinLayout::MaxFovH, 2.0 * FMath::RadiansToDegrees(FMath::Atan(Half)));
	}

	/**
	 * Value for UCameraComponent::FieldOfView. By default the engine keeps the vertical angle that FieldOfView gives
	 * at the camera's own aspect ratio, so the horizontal angle wanted on this screen is converted to that ratio.
	 */
	inline double CameraFov(double FovH, double Aspect, double CameraAspect)
	{
		const double Half = FMath::Tan(FMath::DegreesToRadians(ScreenFovH(FovH, Aspect) / 2.0));
		return 2.0 * FMath::RadiansToDegrees(FMath::Atan(Half / Aspect * CameraAspect));
	}

	inline double Smooth(double Share)
	{
		const double Value = FMath::Clamp(Share, 0.0, 1.0);
		return Value * Value * (3.0 - 2.0 * Value);
	}

	/** Half of the size of a model part along an axis. */
	inline double PartReach(const FModelPart& Part, const FVector& Axis)
	{
		const FVector Up = Part.Up.GetSafeNormal();
		const FVector Side = FVector::CrossProduct(Up, Part.Forward).GetSafeNormal();
		const FVector Forward = FVector::CrossProduct(Side, Up);
		const double X = FMath::Abs(FVector::DotProduct(Forward, Axis)) * Part.Size.X / 2.0;
		const double Y = FMath::Abs(FVector::DotProduct(Side, Axis)) * Part.Size.Y / 2.0;
		const double Z = FMath::Abs(FVector::DotProduct(Up, Axis)) * Part.Size.Z / 2.0;
		return Part.Shape == EModelShape::Sphere ? FMath::Sqrt(X * X + Y * Y + Z * Z) : X + Y + Z;
	}

	/** The upper shelf holds the first three pots. */
	inline bool IsUpperPot(int32 Pot)
	{
		return Pot < PotCount / 2;
	}

	/** Makes a plant as big as the rack allows, moving it towards the viewer if its back sticks out. */
	inline FCabinPlantFit FitPlant(const TArray<FModelPart>& Parts, bool bUpper)
	{
		const FVector Forward(1.0, 0.0, 0.0);
		const FVector Right(0.0, 1.0, 0.0);
		const FVector Up(0.0, 0.0, 1.0);
		double Top = 1.0;
		double Side = 1.0;
		double Front = 1.0;
		for (const FModelPart& Part : Parts)
		{
			Top = FMath::Max(Top, Part.Center.Z + PartReach(Part, Up));
			Side = FMath::Max(Side, FMath::Abs(Part.Center.Y) + PartReach(Part, Right));
			Front = FMath::Max(Front, Part.Center.X + PartReach(Part, Forward));
		}
		FCabinPlantFit Fit;
		Fit.Scale = FMath::Min(PlantHeight / Top, FMath::Min(PlantHalfWidth / Side, PlantFront / Front));
		for (int32 Attempt = 0; Attempt < 60; ++Attempt)
		{
			Fit.Shift = 0.0;
			for (const FModelPart& Part : Parts)
			{
				const double PartTop = (Part.Center.Z + PartReach(Part, Up)) * Fit.Scale;
				const double Limit = bUpper ? UpperBack : PartTop > ShelfHeight ? ShelfBack : LowerBack;
				Fit.Shift = FMath::Max(Fit.Shift, (PartReach(Part, Forward) - Part.Center.X) * Fit.Scale - Limit);
			}
			if (Fit.Shift <= PlantMaxShift)
			{
				break;
			}
			Fit.Scale *= 0.97;
		}
		return Fit;
	}

	/** Sprouts are smaller, but still visible. Growth is 0..100. */
	inline double GrowthScale(double Growth)
	{
		return FMath::Lerp(0.55, 1.0, FMath::Clamp(Growth / 100.0, 0.0, 1.0));
	}
}

/** Camera travel between the views and the window that slides in at the end of it. */
struct FCabinMotion
{
	static constexpr double Duration = 0.8;
	static constexpr double WindowDelay = 0.4;	// Share of the way without a window.
	static constexpr double WindowDuration = 0.3;

	ECabinFocus Focus = ECabinFocus::Seat;
	ECabinFocus Window = ECabinFocus::Seat;	// The window on the screen, also while it slides away.
	double WindowOpen = 0.0;
	double Time = Duration;
	CabinLayout::FView From = CabinLayout::SeatView;
	CabinLayout::FView Current = CabinLayout::SeatView;

	void Go(ECabinFocus NewFocus)
	{
		if (NewFocus == Focus)
		{
			return;
		}
		// Start from where the camera is now: the target may change on the way.
		From = Current;
		Time = 0.0;
		Focus = NewFocus;
		if (NewFocus != ECabinFocus::Seat)
		{
			Window = NewFocus;
		}
	}

	void Advance(double DeltaSeconds)
	{
		Time = FMath::Min(Duration, Time + DeltaSeconds);
		const double Share = CabinRules::Smooth(Time / Duration);
		const CabinLayout::FView& To = CabinRules::ViewOf(Focus);
		Current.Location = FMath::Lerp(From.Location, To.Location, Share);
		Current.Target = FMath::Lerp(From.Target, To.Target, Share);
		Current.FovH = FMath::Lerp(From.FovH, To.FovH, Share);

		const bool bOpen = Focus != ECabinFocus::Seat && Time >= Duration * WindowDelay;
		const double Step = DeltaSeconds / WindowDuration;
		WindowOpen = FMath::Clamp(WindowOpen + (bOpen ? Step : -Step), 0.0, 1.0);
	}

	bool IsMoving() const { return Time < Duration; }
};
