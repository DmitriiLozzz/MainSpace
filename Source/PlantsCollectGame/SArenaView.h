#pragma once

#include "CoreMinimal.h"
#include "ArenaActor.h"
#include "Brushes/SlateColorBrush.h"
#include "Widgets/DeclarativeSyntaxSupport.h"
#include "Widgets/SLeafWidget.h"

DECLARE_DELEGATE_OneParam(FOnArenaCellClicked, int32);

/** Transparent full-screen layer over the 3D arena: drag to rotate, tap to pick a cell, labels on top of units. */
class SArenaView : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SArenaView) {}
		SLATE_ARGUMENT(TWeakObjectPtr<AArenaActor>, Arena)
		SLATE_EVENT(FOnArenaCellClicked, OnCellClicked)
	SLATE_END_ARGS()

	SArenaView();
	void Construct(const FArguments& InArgs);

	virtual FVector2D ComputeDesiredSize(float LayoutScaleMultiplier) const override;
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect, FSlateWindowElementList& OutDrawElements,
		int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override;
	virtual FReply OnMouseButtonDown(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override;
	virtual FReply OnMouseMove(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override;
	virtual FReply OnMouseButtonUp(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override;
	virtual FReply OnMouseWheel(const FGeometry& MyGeometry, const FPointerEvent& MouseEvent) override;

private:
	bool Project(const FGeometry& Geometry, const FVector& Point, FVector2D& OutLocal) const;
	int32 Pick(const FGeometry& Geometry, const FVector2D& Local) const;

	TWeakObjectPtr<AArenaActor> ArenaPtr;
	FOnArenaCellClicked CellClicked;
	FSlateColorBrush WhiteBrush;
	FVector2D PressedAt = FVector2D::ZeroVector;
	FVector2D LastDrag = FVector2D::ZeroVector;
	bool bDragged = false;
};
