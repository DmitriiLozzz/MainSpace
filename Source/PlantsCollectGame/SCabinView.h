#pragma once

#include "CoreMinimal.h"
#include "Brushes/SlateColorBrush.h"
#include "CabinActor.h"
#include "Widgets/DeclarativeSyntaxSupport.h"
#include "Widgets/SLeafWidget.h"

DECLARE_DELEGATE_OneParam(FOnCabinPicked, FCabinPick);

/** Transparent full-screen layer over the 3D cabin: turns taps into picks, writes names over the things. */
class SCabinView : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SCabinView) {}
		SLATE_ARGUMENT(TWeakObjectPtr<ACabinActor>, Cabin)
		SLATE_EVENT(FOnCabinPicked, OnPicked)
	SLATE_END_ARGS()

	SCabinView();
	void Construct(const FArguments& InArgs);

	virtual FVector2D ComputeDesiredSize(float LayoutScaleMultiplier) const override;
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect, FSlateWindowElementList& OutDrawElements,
		int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override;
	virtual FReply OnMouseButtonDown(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override;
	virtual FReply OnMouseButtonDoubleClick(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override;

private:
	/** Place of a name on the screen. False if it is not shown. */
	bool GetLabel(const FGeometry& Geometry, ECabinFocus Item, FVector2D& OutCenter, FVector2D& OutTextSize) const;
	bool Pick(const FGeometry& Geometry, const FVector2D& Local, FCabinPick& OutPick) const;

	TWeakObjectPtr<ACabinActor> CabinPtr;
	FOnCabinPicked Picked;
	FSlateColorBrush WhiteBrush;
};
