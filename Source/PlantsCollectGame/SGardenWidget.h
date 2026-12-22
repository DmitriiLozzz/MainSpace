#pragma once

#include "CoreMinimal.h"
#include "Brushes/SlateColorBrush.h"
#include "UObject/WeakObjectPtr.h"
#include "Widgets/DeclarativeSyntaxSupport.h"
#include "Widgets/SCompoundWidget.h"
#include "GardenTypes.h"

class SVerticalBox;
class UGardenSubsystem;
struct FRandomStream;

/** Prototype garden screen made of plain rectangles, no assets needed. */
class SGardenWidget : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SGardenWidget) {}
		SLATE_ARGUMENT(TWeakObjectPtr<UGardenSubsystem>, Garden)
	SLATE_END_ARGS()

	SGardenWidget();
	void Construct(const FArguments& InArgs);
	virtual void Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime) override;

private:
	using FAction = TFunction<FString(FGardenState&, FRandomStream&)>;

	const FGardenPlant* GetPlant(int32 Pot) const;
	TSharedRef<SWidget> MakeButton(TAttribute<FText> Label, TAttribute<bool> Enabled, FAction Action) const;
	TSharedRef<SWidget> MakeCommand(TAttribute<FText> Label, TAttribute<bool> Enabled, TFunction<void(UGardenSubsystem&)> Command) const;
	TSharedRef<SWidget> MakeSkipButton(const FString& Label, float Hours) const;
	TSharedRef<SWidget> MakeBar(const FString& Label, FLinearColor Color, int32 Pot, float FGardenPlant::* Stat) const;
	TSharedRef<SWidget> MakePot(int32 Pot) const;
	const FMerchantOffer* GetOffer(int32 Index) const;
	TSharedRef<SWidget> MakeMerchant() const;
	TSharedRef<SWidget> MakeOffer(int32 Index) const;
	void RebuildHerbarium();

	TWeakObjectPtr<UGardenSubsystem> GardenPtr;
	TSharedPtr<SVerticalBox> HerbariumBox;
	FString HerbariumKey;
	FSlateColorBrush WhiteBrush;
};
