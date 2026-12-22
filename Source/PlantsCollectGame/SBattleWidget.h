#pragma once

#include "CoreMinimal.h"
#include "Battle.h"
#include "Brushes/SlateColorBrush.h"
#include "UObject/WeakObjectPtr.h"
#include "Widgets/DeclarativeSyntaxSupport.h"
#include "Widgets/SCompoundWidget.h"

class UGardenSubsystem;

/** Prototype battle screen: the board and a side panel that wraps below it on a portrait phone. */
class SBattleWidget : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SBattleWidget) {}
		SLATE_ARGUMENT(TWeakObjectPtr<UGardenSubsystem>, Garden)
	SLATE_END_ARGS()

	SBattleWidget();
	void Construct(const FArguments& InArgs);
	virtual void Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime) override;

private:
	enum class EHighlight : uint8
	{
		None,
		Reachable,
		Target,
		Selected
	};

	const FBattle* GetBattle() const;
	const FBattleUnit* GetUnit(int32 Cell) const;
	const FBattleUnit* GetSelected() const;
	void RefreshHighlights();

	TSharedRef<SWidget> MakeCell(int32 Cell);
	TSharedRef<SWidget> MakePanel();
	TSharedRef<SWidget> MakeAbility(int32 Slot);
	TSharedRef<SWidget> MakePod(int32 Pod);

	FLinearColor CellColor(int32 Cell) const;
	FLinearColor FrameColor(int32 Cell) const;
	FString CellText(int32 Cell) const;
	FString PopupText(int32 Cell) const;
	FString InspectText() const;
	FString ResultText() const;

	TWeakObjectPtr<UGardenSubsystem> GardenPtr;
	FSlateColorBrush WhiteBrush;
	TArray<EHighlight> Highlights;
	TArray<int32> Previews;
	int32 InspectedCell = INDEX_NONE;
};
