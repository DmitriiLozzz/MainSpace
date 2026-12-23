#pragma once

#include "CoreMinimal.h"
#include "Brushes/SlateColorBrush.h"
#include "CabinRules.h"
#include "UObject/WeakObjectPtr.h"
#include "Widgets/DeclarativeSyntaxSupport.h"
#include "Widgets/SCompoundWidget.h"

class ACabinActor;
class SGardenWidget;
class UGardenSubsystem;

/** Interface of the cabin: names of the things, the last message and the windows of the helm, the garden and the radio. */
class SCabinWidget : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SCabinWidget) {}
		SLATE_ARGUMENT(TWeakObjectPtr<UGardenSubsystem>, Garden)
		SLATE_ARGUMENT(TWeakObjectPtr<ACabinActor>, Cabin)
	SLATE_END_ARGS()

	SCabinWidget();
	void Construct(const FArguments& InArgs);
	virtual void Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime) override;

private:
	void HandlePick(FCabinPick Pick);
	FMargin GetWindowPadding() const;
	TSharedRef<SWidget> MakeMessages() const;
	TSharedRef<SWidget> MakeNote(TAttribute<FText> Content, const FLinearColor& Color) const;
	TSharedRef<SWidget> MakeWindow();
	TSharedRef<SWidget> MakeComms() const;

	TWeakObjectPtr<UGardenSubsystem> GardenPtr;
	TWeakObjectPtr<ACabinActor> CabinPtr;
	TSharedPtr<SGardenWidget> GardenWindow;
	FSlateColorBrush WhiteBrush;
	FVector2D ScreenSize = FVector2D(1080.0, 1920.0);
};
