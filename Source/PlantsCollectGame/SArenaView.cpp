#include "SArenaView.h"

#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Rendering/DrawElements.h"
#include "Rendering/SlateRenderer.h"
#include "Styling/CoreStyle.h"

SArenaView::SArenaView()
	: WhiteBrush(FLinearColor::White)
{
}

void SArenaView::Construct(const FArguments& InArgs)
{
	ArenaPtr = InArgs._Arena;
	CellClicked = InArgs._OnCellClicked;
}

FVector2D SArenaView::ComputeDesiredSize(float LayoutScaleMultiplier) const
{
	return FVector2D(1.0, 1.0);
}

bool SArenaView::Project(const FGeometry& Geometry, const FVector& Point, FVector2D& OutLocal) const
{
	const UWorld* World = ArenaPtr->GetWorld();
	const APlayerController* Player = World->GetFirstPlayerController();
	UGameViewportClient* Viewport = World->GetGameViewport();
	FVector2D Screen;
	if (!Player || !Viewport || !UGameplayStatics::ProjectWorldToScreen(Player, Point, Screen))
	{
		return false;
	}
	FVector2D Pixels;
	Viewport->GetViewportSize(Pixels);
	if (Pixels.X < 1.0 || Pixels.Y < 1.0)
	{
		return false;
	}
	// This widget covers the whole viewport.
	const FVector2D Size = Geometry.GetLocalSize();
	OutLocal = FVector2D(Screen.X / Pixels.X * Size.X, Screen.Y / Pixels.Y * Size.Y);
	return true;
}

int32 SArenaView::Pick(const FGeometry& Geometry, const FVector2D& Local) const
{
	const UWorld* World = ArenaPtr->GetWorld();
	const APlayerController* Player = World->GetFirstPlayerController();
	UGameViewportClient* Viewport = World->GetGameViewport();
	const FVector2D Size = Geometry.GetLocalSize();
	if (!Player || !Viewport || Size.X < 1.0 || Size.Y < 1.0)
	{
		return INDEX_NONE;
	}
	FVector2D Pixels;
	Viewport->GetViewportSize(Pixels);
	FVector Origin;
	FVector Direction;
	const FVector2D Screen(Local.X / Size.X * Pixels.X, Local.Y / Size.Y * Pixels.Y);
	return UGameplayStatics::DeprojectScreenToWorld(Player, Screen, Origin, Direction) ? ArenaPtr->PickCell(Origin, Direction) : INDEX_NONE;
}

FReply SArenaView::OnMouseButtonDown(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent)
{
	PressedAt = MyGeometry.AbsoluteToLocal(MouseEvent.GetScreenSpacePosition());
	LastDrag = PressedAt;
	bDragged = false;
	return FReply::Handled().CaptureMouse(AsShared());
}

FReply SArenaView::OnMouseMove(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent)
{
	if (!HasMouseCapture() || !ArenaPtr.IsValid())
	{
		return FReply::Unhandled();
	}
	const FVector2D Local = MyGeometry.AbsoluteToLocal(MouseEvent.GetScreenSpacePosition());
	constexpr double TapTolerance = 14.0;
	if (!bDragged && FVector2D::Distance(Local, PressedAt) > TapTolerance)
	{
		bDragged = true;
		LastDrag = Local;
	}
	if (bDragged)
	{
		constexpr double DegreesPerUnit = 0.3;
		const FVector2D Delta = Local - LastDrag;
		ArenaPtr->Orbit(Delta.X * DegreesPerUnit, Delta.Y * DegreesPerUnit);
		LastDrag = Local;
	}
	return FReply::Handled();
}

FReply SArenaView::OnMouseButtonUp(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent)
{
	if (!HasMouseCapture())
	{
		return FReply::Unhandled();
	}
	if (!bDragged && ArenaPtr.IsValid())
	{
		const int32 Cell = Pick(MyGeometry, PressedAt);
		if (Cell != INDEX_NONE)
		{
			CellClicked.ExecuteIfBound(Cell);
		}
	}
	return FReply::Handled().ReleaseMouseCapture();
}

FReply SArenaView::OnMouseWheel(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent)
{
	if (ArenaPtr.IsValid())
	{
		ArenaPtr->Zoom(MouseEvent.GetWheelDelta());
	}
	return FReply::Handled();
}

int32 SArenaView::OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect, FSlateWindowElementList& OutDrawElements,
	int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const
{
	const FBattle* Battle = ArenaPtr.IsValid() ? ArenaPtr->GetBattle() : nullptr;
	if (!Battle)
	{
		return LayerId;
	}

	const TSharedRef<FSlateFontMeasure> Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
	const auto DrawBox = [&](const FVector2D& Position, const FVector2D& Size, const FLinearColor& Color, int32 Layer)
	{
		FSlateDrawElement::MakeBox(OutDrawElements, Layer,
			AllottedGeometry.ToPaintGeometry(FVector2f(Size), FSlateLayoutTransform(FVector2f(Position))), &WhiteBrush, ESlateDrawEffect::None, Color);
	};
	const auto DrawCentered = [&](const FVector2D& Center, const FString& Text, int32 FontSize, const FLinearColor& Color)
	{
		const FSlateFontInfo Font = FCoreStyle::GetDefaultFontStyle("Bold", FontSize);
		const FVector2D Size = Measure->Measure(Text, Font);
		const FVector2D Position = Center - Size * 0.5;
		DrawBox(Position - FVector2D(4.0, 1.0), Size + FVector2D(8.0, 2.0), FLinearColor(0.f, 0.f, 0.f, 0.55f), LayerId + 1);
		FSlateDrawElement::MakeText(OutDrawElements, LayerId + 2,
			AllottedGeometry.ToPaintGeometry(FVector2f(Size), FSlateLayoutTransform(FVector2f(Position))), Text, Font, ESlateDrawEffect::None, Color);
	};

	const FVector2D ViewSize = AllottedGeometry.GetLocalSize();
	for (int32 Index = 0; Index < Battle->Units.Num(); ++Index)
	{
		const FBattleUnit& Unit = Battle->Units[Index];
		if (!Unit.IsAlive())
		{
			continue;
		}
		const FLinearColor Team = Unit.bPlayer ? FLinearColor(0.35f, 1.f, 0.4f) : FLinearColor(1.f, 0.4f, 0.35f);
		FVector2D Place;
		if (!ArenaPtr->FacesCamera(Unit.Cell))
		{
			// The unit is behind the arena: show at the rim which way to turn.
			FVector2D Center;
			if (Project(AllottedGeometry, FVector::ZeroVector, Center))
			{
				const FVector2D Direction = ArenaPtr->GetScreenDirection(Battle->Arena.Cells[Unit.Cell].Position);
				const double Rim = FMath::Min(ViewSize.X, ViewSize.Y) * 0.4;
				DrawCentered(Center + FVector2D(Direction.X, -Direction.Y) * Rim, FString::Printf(TEXT("сзади: %s"), *Unit.Name), 12, Team);
			}
			continue;
		}
		if (!Project(AllottedGeometry, ArenaPtr->GetUnitPoint(Index, 120.0), Place))
		{
			continue;
		}
		FString Status = Unit.Name;
		if (Unit.Shield > 0)
		{
			Status += FString::Printf(TEXT(" щит %d"), Unit.Shield);
		}
		if (Unit.Poison > 0)
		{
			Status += TEXT(" яд");
		}
		if (Unit.Sleep > 0)
		{
			Status += TEXT(" сон");
		}
		if (Unit.Root > 0)
		{
			Status += TEXT(" корни");
		}
		DrawCentered(Place - FVector2D(0.0, 16.0), Status, 12, Team);

		const FVector2D BarSize(90.0, 8.0);
		const FVector2D BarPlace = Place - FVector2D(BarSize.X / 2.0, 0.0);
		const double Share = static_cast<double>(Unit.Health) / Unit.MaxHealth;
		DrawBox(BarPlace, BarSize, FLinearColor(0.f, 0.f, 0.f, 0.8f), LayerId + 1);
		DrawBox(BarPlace, FVector2D(BarSize.X * Share, BarSize.Y), Team, LayerId + 2);
	}

	for (int32 Cell = 0; Cell < Battle->Cells.Num(); ++Cell)
	{
		const FBattleCell& Source = Battle->Cells[Cell];
		const int32 Preview = ArenaPtr->GetPreview(Cell);
		if ((Source.PopupTime <= 0.f && Preview == 0) || !ArenaPtr->FacesCamera(Cell))
		{
			continue;
		}
		FVector2D Place;
		// Popups float up while they fade.
		if (Project(AllottedGeometry, ArenaPtr->GetCellPoint(Cell, 60.0 + (Source.PopupTime > 0.f ? 50.0 * (1.2 - Source.PopupTime) : 0.0)), Place))
		{
			if (Source.PopupTime > 0.f)
			{
				DrawCentered(Place, Source.Popup, 26, FLinearColor(1.f, 0.85f, 0.1f));
			}
			else
			{
				DrawCentered(Place, FString::Printf(TEXT("-%d"), Preview), 18, FLinearColor(1.f, 0.7f, 0.6f));
			}
		}
	}
	return LayerId + 3;
}
