#include "SCabinView.h"

#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Rendering/DrawElements.h"
#include "Rendering/SlateRenderer.h"
#include "Styling/CoreStyle.h"

// Named, because the engine may glue several .cpp files together.
namespace CabinLabels
{
	const ECabinFocus Items[] = { ECabinFocus::Helm, ECabinFocus::Garden, ECabinFocus::Comms };
	const FVector2D Margin(18.0, 10.0);

	FString TextOf(ECabinFocus Item)
	{
		return Item == ECabinFocus::Garden ? TEXT("Сад") : Item == ECabinFocus::Comms ? TEXT("Рация") : TEXT("Штурвал");
	}

	FSlateFontInfo Font()
	{
		return FCoreStyle::GetDefaultFontStyle("Bold", 26);
	}
}

SCabinView::SCabinView()
	: WhiteBrush(FLinearColor::White)
{
}

void SCabinView::Construct(const FArguments& InArgs)
{
	CabinPtr = InArgs._Cabin;
	Picked = InArgs._OnPicked;
}

FVector2D SCabinView::ComputeDesiredSize(float LayoutScaleMultiplier) const
{
	return FVector2D(1.0, 1.0);
}

bool SCabinView::GetLabel(const FGeometry& Geometry, ECabinFocus Item, FVector2D& OutCenter, FVector2D& OutTextSize) const
{
	const ACabinActor* Cabin = CabinPtr.Get();
	if (!Cabin || Cabin->GetFocus() != ECabinFocus::Seat || Cabin->IsMoving())
	{
		return false;
	}
	const UWorld* World = Cabin->GetWorld();
	const APlayerController* Player = World->GetFirstPlayerController();
	UGameViewportClient* Viewport = World->GetGameViewport();
	FVector2D Screen;
	if (!Player || !Viewport || !UGameplayStatics::ProjectWorldToScreen(Player, Cabin->GetLabelPoint(Item), Screen))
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
	OutCenter = FVector2D(Screen.X / Pixels.X * Size.X, Screen.Y / Pixels.Y * Size.Y);
	const FVector2D TextSize = FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(CabinLabels::TextOf(Item), CabinLabels::Font());
	OutTextSize = TextSize;
	return true;
}

bool SCabinView::Pick(const FGeometry& Geometry, const FVector2D& Local, FCabinPick& OutPick) const
{
	const ACabinActor* Cabin = CabinPtr.Get();
	if (!Cabin)
	{
		return false;
	}
	// A name works like the thing under it.
	for (const ECabinFocus Item : CabinLabels::Items)
	{
		FVector2D Center;
		FVector2D TextSize;
		if (GetLabel(Geometry, Item, Center, TextSize))
		{
			const FVector2D Half = TextSize * 0.5 + CabinLabels::Margin;
			if (FMath::Abs(Local.X - Center.X) <= Half.X && FMath::Abs(Local.Y - Center.Y) <= Half.Y)
			{
				OutPick.Focus = Item;
				return true;
			}
		}
	}

	const UWorld* World = Cabin->GetWorld();
	const APlayerController* Player = World->GetFirstPlayerController();
	UGameViewportClient* Viewport = World->GetGameViewport();
	const FVector2D Size = Geometry.GetLocalSize();
	if (!Player || !Viewport || Size.X < 1.0 || Size.Y < 1.0)
	{
		return false;
	}
	FVector2D Pixels;
	Viewport->GetViewportSize(Pixels);
	FVector Origin;
	FVector Direction;
	const FVector2D Screen(Local.X / Size.X * Pixels.X, Local.Y / Size.Y * Pixels.Y);
	if (!UGameplayStatics::DeprojectScreenToWorld(Player, Screen, Origin, Direction))
	{
		return false;
	}
	OutPick = Cabin->Pick(Origin, Direction);
	return true;
}

FReply SCabinView::OnMouseButtonDown(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent)
{
	const FVector2D Local = MyGeometry.AbsoluteToLocal(MouseEvent.GetScreenSpacePosition());
	FCabinPick Result;
	if (Pick(MyGeometry, Local, Result))
	{
		Picked.ExecuteIfBound(Result);
	}
	return FReply::Handled();
}

FReply SCabinView::OnMouseButtonDoubleClick(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent)
{
	// Quick taps are ordinary taps.
	return OnMouseButtonDown(MyGeometry, MouseEvent);
}

int32 SCabinView::OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect, FSlateWindowElementList& OutDrawElements,
	int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const
{
	for (const ECabinFocus Item : CabinLabels::Items)
	{
		FVector2D Center;
		FVector2D TextSize;
		if (!GetLabel(AllottedGeometry, Item, Center, TextSize))
		{
			continue;
		}
		const FVector2D TextPlace = Center - TextSize * 0.5;
		const FVector2D BoxPlace = TextPlace - CabinLabels::Margin;
		const FVector2D BoxSize = TextSize + CabinLabels::Margin * 2.0;
		FSlateDrawElement::MakeBox(OutDrawElements, LayerId + 1,
			AllottedGeometry.ToPaintGeometry(FVector2f(BoxSize), FSlateLayoutTransform(FVector2f(BoxPlace))), &WhiteBrush, ESlateDrawEffect::None, FLinearColor(0.02f, 0.03f, 0.08f, 0.8f));
		FSlateDrawElement::MakeText(OutDrawElements, LayerId + 2,
			AllottedGeometry.ToPaintGeometry(FVector2f(TextSize), FSlateLayoutTransform(FVector2f(TextPlace))), CabinLabels::TextOf(Item), CabinLabels::Font(), ESlateDrawEffect::None, FLinearColor(1.f, 0.85f, 0.35f));
	}
	return LayerId + 2;
}
