#pragma once

#include "CoreMinimal.h"
#include "GardenSubsystem.h"
#include "GardenTypes.h"
#include "Styling/CoreStyle.h"
#include "UObject/WeakObjectPtr.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Text/STextBlock.h"

/** Plain building blocks shared by the prototype screens. */
namespace PrototypeUi
{
	inline TSharedRef<SWidget> Text(TAttribute<FText> Content, int32 FontSize, TAttribute<FSlateColor> Color = FSlateColor(FLinearColor::White))
	{
		return SNew(STextBlock)
			.Text(Content)
			.Font(FCoreStyle::GetDefaultFontStyle("Regular", FontSize))
			.ColorAndOpacity(Color)
			.AutoWrapText(true);
	}

	inline TSharedRef<SWidget> Button(TAttribute<FText> Label, TAttribute<bool> Enabled, TFunction<void()> OnClick)
	{
		return SNew(SButton)
			.IsEnabled(Enabled)
			.ContentPadding(FMargin(14.f, 10.f))
			.OnClicked_Lambda([OnClick]()
			{
				OnClick();
				return FReply::Handled();
			})
			[
				SNew(STextBlock)
				.Text(Label)
				.Font(FCoreStyle::GetDefaultFontStyle("Bold", 18))
				.AutoWrapText(true)
			];
	}

	/** Button that gives a command to the garden. */
	inline TSharedRef<SWidget> Command(TWeakObjectPtr<UGardenSubsystem> Garden, TAttribute<FText> Label, TAttribute<bool> Enabled, TFunction<void(UGardenSubsystem&)> OnCommand)
	{
		return Button(Label, Enabled, [Garden, OnCommand]()
		{
			if (UGardenSubsystem* Target = Garden.Get())
			{
				OnCommand(*Target);
			}
		});
	}

	using FGardenAction = TFunction<FString(FGardenState&, FRandomStream&)>;

	/** Button that runs one of the actions from GardenRules. */
	inline TSharedRef<SWidget> Action(TWeakObjectPtr<UGardenSubsystem> Garden, TAttribute<FText> Label, TAttribute<bool> Enabled, FGardenAction OnAction)
	{
		return Command(Garden, Label, Enabled, [OnAction](UGardenSubsystem& Target) { Target.Run(OnAction); });
	}

	/** Dark background shade of a rarity. */
	inline FLinearColor RarityColor(EPlantRarity Rarity)
	{
		switch (Rarity)
		{
		case EPlantRarity::Rare: return FLinearColor(0.02f, 0.08f, 0.25f);
		case EPlantRarity::Epic: return FLinearColor(0.14f, 0.03f, 0.25f);
		case EPlantRarity::Legendary: return FLinearColor(0.35f, 0.16f, 0.01f);
		case EPlantRarity::Mythic: return FLinearColor(0.4f, 0.01f, 0.08f);
		default: return FLinearColor(0.03f, 0.12f, 0.04f);
		}
	}

	/** Bright text shade of a rarity. */
	inline FLinearColor RarityTextColor(EPlantRarity Rarity)
	{
		switch (Rarity)
		{
		case EPlantRarity::Rare: return FLinearColor(0.2f, 0.5f, 1.f);
		case EPlantRarity::Epic: return FLinearColor(0.7f, 0.25f, 1.f);
		case EPlantRarity::Legendary: return FLinearColor(1.f, 0.55f, 0.05f);
		case EPlantRarity::Mythic: return FLinearColor(1.f, 0.08f, 0.25f);
		default: return FLinearColor(0.7f, 0.9f, 0.7f);
		}
	}
}
