#pragma once

#include "CoreMinimal.h"
#include "Brushes/SlateColorBrush.h"
#include "GardenTypes.h"
#include "UObject/WeakObjectPtr.h"
#include "Widgets/DeclarativeSyntaxSupport.h"
#include "Widgets/SCompoundWidget.h"

class UGardenSubsystem;

/** Helm window: where to fly. The arena, the port with its merchant and events. */
class SHelmWidget : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SHelmWidget) {}
		SLATE_ARGUMENT(TWeakObjectPtr<UGardenSubsystem>, Garden)
	SLATE_END_ARGS()

	SHelmWidget();
	void Construct(const FArguments& InArgs);

private:
	const FMerchantOffer* GetOffer(int32 Index) const;
	TSharedRef<SWidget> MakeMerchant() const;
	TSharedRef<SWidget> MakeOffer(int32 Index) const;

	TWeakObjectPtr<UGardenSubsystem> GardenPtr;
	FSlateColorBrush WhiteBrush;
	bool bPortOpen = false;
};
