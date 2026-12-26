#pragma once

#include "CoreMinimal.h"
#include "Brushes/SlateColorBrush.h"
#include "UObject/WeakObjectPtr.h"
#include "Widgets/DeclarativeSyntaxSupport.h"
#include "Widgets/SCompoundWidget.h"
#include "GardenTypes.h"
#include "PrototypeUi.h"

class SScrollBox;
class SVerticalBox;
class UGardenSubsystem;

/** Garden window: pots and herbarium. Made of plain rectangles, no assets needed. */
class SGardenWidget : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SGardenWidget) {}
		SLATE_ARGUMENT(TWeakObjectPtr<UGardenSubsystem>, Garden)
	SLATE_END_ARGS()

	SGardenWidget();
	void Construct(const FArguments& InArgs);
	virtual void Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime) override;

	/** Shows the card of one pot, or of all of them for INDEX_NONE. */
	void ShowPot(int32 Pot);

private:
	void ShowHerbarium();
	const FGardenPlant* GetPlant(int32 Pot) const;
	TSharedRef<SWidget> MakeButton(TAttribute<FText> Label, TAttribute<bool> Enabled, PrototypeUi::FGardenAction Action) const;
	TSharedRef<SWidget> MakeCommand(TAttribute<FText> Label, TAttribute<bool> Enabled, TFunction<void(UGardenSubsystem&)> Command) const;
	TSharedRef<SWidget> MakeSkipButton(const FString& Label, float Hours) const;
	TSharedRef<SWidget> MakeBar(const FString& Label, FLinearColor Color, int32 Pot, float FGardenPlant::* Stat) const;
	TSharedRef<SWidget> MakePot(int32 Pot) const;
	void RebuildHerbarium();

	TWeakObjectPtr<UGardenSubsystem> GardenPtr;
	TSharedPtr<SScrollBox> Scroll;
	TSharedPtr<SVerticalBox> HerbariumBox;
	FString HerbariumKey;
	FSlateColorBrush WhiteBrush;
	int32 ShownPot = INDEX_NONE;
	bool bHerbarium = false;
};
