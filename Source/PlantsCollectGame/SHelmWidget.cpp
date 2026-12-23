#include "SHelmWidget.h"

#include "GardenRules.h"
#include "GardenSubsystem.h"
#include "PrototypeUi.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"

SHelmWidget::SHelmWidget()
	: WhiteBrush(FLinearColor::White)
{
}

void SHelmWidget::Construct(const FArguments& InArgs)
{
	GardenPtr = InArgs._Garden;

	const TAttribute<FText> BattleText = TAttribute<FText>::CreateLambda([this]()
	{
		const UGardenSubsystem* Garden = GardenPtr.Get();
		if (!Garden)
		{
			return FText::GetEmpty();
		}
		int32 Fighters = 0;
		for (int32 Pot = 0; Pot < GardenRules::PotCount; ++Pot)
		{
			Fighters += Garden->IsInSquad(Pot) ? 1 : 0;
		}
		const int32 Stage = Garden->GetState().Stage;
		return FText::FromString(FString::Printf(TEXT("НА АРЕНУ! Бой %d%s: %s, %s. Отряд %d/%d"), Stage,
			FBattle::IsBossStage(Stage) ? TEXT(" - ЧЕМПИОН") : TEXT(""), FArena::Name(FBattle::ShapeOf(Stage)), FBattle::BiomeName(Stage), Fighters, FBattle::SquadLimit));
	});

	const TAttribute<FText> PortText = TAttribute<FText>::CreateLambda([this]()
	{
		return FText::FromString(bPortOpen ? TEXT("ПОРТ: закрыть лавку торговца") : TEXT("ПОРТ: заглянуть к торговцу"));
	});

	ChildSlot
	[
		SNew(SScrollBox)
		+ SScrollBox::Slot().Padding(8.f)
		[
			PrototypeUi::Command(GardenPtr, BattleText, true, [](UGardenSubsystem& Garden) { Garden.StartBattle(); })
		]
		+ SScrollBox::Slot().Padding(8.f, 0.f, 8.f, 8.f)
		[
			PrototypeUi::Text(FText::FromString(TEXT("Отряд собирается в саду: стеллаж слева от штурвала")), 18)
		]
		+ SScrollBox::Slot().Padding(8.f)
		[
			PrototypeUi::Button(PortText, true, [this]() { bPortOpen = !bPortOpen; })
		]
		+ SScrollBox::Slot()
		[
			SNew(SBox)
			.Visibility_Lambda([this]() { return bPortOpen ? EVisibility::Visible : EVisibility::Collapsed; })
			[
				MakeMerchant()
			]
		]
		+ SScrollBox::Slot().Padding(8.f)
		[
			PrototypeUi::Button(FText::FromString(TEXT("СОБЫТИЯ: скоро")), false, []() {})
		]
	];
}

const FMerchantOffer* SHelmWidget::GetOffer(int32 Index) const
{
	const UGardenSubsystem* Garden = GardenPtr.Get();
	return Garden && Garden->GetState().Offers.IsValidIndex(Index) ? &Garden->GetState().Offers[Index] : nullptr;
}

TSharedRef<SWidget> SHelmWidget::MakeMerchant() const
{
	const TAttribute<FText> Title = TAttribute<FText>::CreateLambda([this]()
	{
		const UGardenSubsystem* Garden = GardenPtr.Get();
		if (!Garden)
		{
			return FText::GetEmpty();
		}
		const FGardenState& State = Garden->GetState();
		const int32 Minutes = FMath::CeilToInt32(State.MerchantTimer / 60.f);
		return FText::FromString(FString::Printf(TEXT("В порту торговец: %s\nУлетает через %d ч %d мин"),
			*GardenRules::MerchantName(State), Minutes / 60, Minutes % 60));
	});

	constexpr int32 OfferSlots = 4;
	const TSharedRef<SWrapBox> OfferBox = SNew(SWrapBox).UseAllottedSize(true);
	for (int32 Index = 0; Index < OfferSlots; ++Index)
	{
		OfferBox->AddSlot().Padding(8.f)[MakeOffer(Index)];
	}
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().Padding(8.f)[PrototypeUi::Text(Title, 24)]
		+ SVerticalBox::Slot().AutoHeight()[OfferBox];
}

TSharedRef<SWidget> SHelmWidget::MakeOffer(int32 Index) const
{
	const TAttribute<FText> Description = TAttribute<FText>::CreateLambda([this, Index]()
	{
		const FMerchantOffer* Offer = GetOffer(Index);
		if (!Offer)
		{
			return FText::GetEmpty();
		}
		switch (Offer->Goods)
		{
		case EMerchantGoods::Plant:
			return FText::FromString(FString::Printf(TEXT("Выращенный боец: %s\n%s"), *GardenRules::Name(Offer->Plant), *GardenRules::Describe(Offer->Plant)));
		case EMerchantGoods::Contraband:
			return FText::FromString(TEXT("Контрабанда: семечко без ярлыка. Может быть чем угодно"));
		default:
			return FText::FromString(FString::Printf(TEXT("%s семечко"), GardenRules::RarityName(Offer->Seed.MinRarity)));
		}
	});
	const TAttribute<FText> Price = TAttribute<FText>::CreateLambda([this, Index]()
	{
		const FMerchantOffer* Offer = GetOffer(Index);
		if (!Offer)
		{
			return FText::GetEmpty();
		}
		return FText::FromString(Offer->bSold ? FString(TEXT("Продано")) : FString::Printf(TEXT("Купить: %d монет"), Offer->Price));
	});
	const TAttribute<bool> CanBuy = TAttribute<bool>::CreateLambda([this, Index]()
	{
		const FMerchantOffer* Offer = GetOffer(Index);
		return Offer && !Offer->bSold && GardenPtr->GetState().Coins >= Offer->Price;
	});

	return SNew(SBox)
		.WidthOverride(500.f)
		[
			SNew(SBorder)
			.BorderImage(&WhiteBrush)
			.BorderBackgroundColor_Lambda([this, Index]()
			{
				const FMerchantOffer* Offer = GetOffer(Index);
				if (!Offer || Offer->Goods == EMerchantGoods::Contraband)
				{
					return FSlateColor(FLinearColor(0.05f, 0.05f, 0.06f));
				}
				return FSlateColor(PrototypeUi::RarityColor(Offer->Goods == EMerchantGoods::Plant ? Offer->Plant.Rarity : Offer->Seed.MinRarity));
			})
			.Padding(FMargin(16.f))
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[PrototypeUi::Text(Description, 18)]
				+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 8.f)
				[
					PrototypeUi::Action(GardenPtr, Price, CanBuy,
						[Index](FGardenState& State, FRandomStream& Random) { return GardenRules::Buy(State, Index, Random); })
				]
			]
		];
}
