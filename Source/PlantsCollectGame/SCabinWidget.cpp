#include "SCabinWidget.h"

#include "CabinActor.h"
#include "GardenSubsystem.h"
#include "PrototypeUi.h"
#include "SCabinView.h"
#include "SGardenWidget.h"
#include "SHelmWidget.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"

SCabinWidget::SCabinWidget()
	: WhiteBrush(FLinearColor::White)
{
}

void SCabinWidget::Construct(const FArguments& InArgs)
{
	GardenPtr = InArgs._Garden;
	CabinPtr = InArgs._Cabin;

	ChildSlot
	[
		SNew(SOverlay)
		+ SOverlay::Slot()
		[
			SNew(SCabinView)
			.Cabin(CabinPtr)
			.OnPicked(FOnCabinPicked::CreateSP(this, &SCabinWidget::HandlePick))
		]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(16.f, 48.f, 16.f, 0.f)
		[
			MakeMessages()
		]
		+ SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Fill)
		.Padding(TAttribute<FMargin>::CreateLambda([this]() { return GetWindowPadding(); }))
		[
			MakeWindow()
		]
	];
}

void SCabinWidget::Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime)
{
	SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
	const FVector2D Size = AllottedGeometry.GetLocalSize();
	ScreenSize = Size;
}

void SCabinWidget::HandlePick(FCabinPick Pick)
{
	ACabinActor* Cabin = CabinPtr.Get();
	if (!Cabin)
	{
		return;
	}
	Cabin->SetFocus(Pick.Focus);
	if (Pick.Focus == ECabinFocus::Garden)
	{
		GardenWindow->ShowPot(Pick.Pot);
	}
}

FMargin SCabinWidget::GetWindowPadding() const
{
	// The window slides in from below the screen. On wide screens it keeps to the middle.
	constexpr double MaxWidth = 1100.0;
	const double Open = CabinPtr.IsValid() ? CabinRules::Smooth(CabinPtr->GetWindowOpen()) : 0.0;
	const double Height = ScreenSize.Y * CabinRules::PanelShare;
	const float Side = static_cast<float>(FMath::Max(0.0, (ScreenSize.X - MaxWidth) / 2.0));
	const float Slide = static_cast<float>(Height * (1.0 - Open));
	const float Top = static_cast<float>(ScreenSize.Y - Height);
	return FMargin(Side, Top + Slide, Side, -Slide);
}

TSharedRef<SWidget> SCabinWidget::MakeNote(TAttribute<FText> Content, const FLinearColor& Color) const
{
	return SNew(SBorder)
		.BorderImage(&WhiteBrush)
		.BorderBackgroundColor(Color)
		.Padding(FMargin(18.f, 10.f))
		.Visibility_Lambda([Content]() { return Content.Get().IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
		[
			PrototypeUi::Text(Content, 22)
		];
}

TSharedRef<SWidget> SCabinWidget::MakeMessages() const
{
	const TAttribute<FText> MessageText = TAttribute<FText>::CreateLambda([this]()
	{
		const UGardenSubsystem* Garden = GardenPtr.Get();
		return Garden ? FText::FromString(Garden->GetMessage()) : FText::GetEmpty();
	});
	const TAttribute<FText> HintText = TAttribute<FText>::CreateLambda([this]()
	{
		return CabinPtr.IsValid() && CabinPtr->HasMissingModels()
			? FText::FromString(TEXT("Модель кабины ещё не загружена в проект. Остановите игру, дождитесь конца импорта и нажмите Play снова. Играть можно и так"))
			: FText::GetEmpty();
	});
	return SNew(SBox)
		.WidthOverride(1000.f)
		.Visibility(EVisibility::HitTestInvisible)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()[MakeNote(MessageText, FLinearColor(0.02f, 0.03f, 0.08f, 0.8f))]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 8.f)[MakeNote(HintText, FLinearColor(0.3f, 0.08f, 0.02f, 0.9f))]
		];
}

TSharedRef<SWidget> SCabinWidget::MakeWindow()
{
	const TAttribute<FText> Title = TAttribute<FText>::CreateLambda([this]()
	{
		const ECabinFocus Window = CabinPtr.IsValid() ? CabinPtr->GetWindow() : ECabinFocus::Seat;
		return FText::FromString(Window == ECabinFocus::Garden ? TEXT("Сад") : Window == ECabinFocus::Comms ? TEXT("Рация") : TEXT("Куда летим, капитан?"));
	});
	const TAttribute<FText> Wealth = TAttribute<FText>::CreateLambda([this]()
	{
		const UGardenSubsystem* Garden = GardenPtr.Get();
		return Garden
			? FText::FromString(FString::Printf(TEXT("Монеты: %d    Семена: %d"), Garden->GetState().Coins, Garden->GetState().Seeds.Num()))
			: FText::GetEmpty();
	});
	const auto ShowFor = [this](ECabinFocus Window)
	{
		return TAttribute<EVisibility>::CreateLambda([this, Window]()
		{
			return CabinPtr.IsValid() && CabinPtr->GetWindow() == Window ? EVisibility::Visible : EVisibility::Collapsed;
		});
	};

	return SNew(SBorder)
		.BorderImage(&WhiteBrush)
		.BorderBackgroundColor(FLinearColor(0.012f, 0.016f, 0.04f, 0.94f))
		.Padding(FMargin(12.f, 12.f, 12.f, 24.f))
		.Visibility_Lambda([this]() { return CabinPtr.IsValid() && CabinPtr->GetWindowOpen() > 0.0 ? EVisibility::Visible : EVisibility::Collapsed; })
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).Padding(8.f, 0.f)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight()[PrototypeUi::Text(Title, 28, FSlateColor(FLinearColor(1.f, 0.85f, 0.35f)))]
					+ SVerticalBox::Slot().AutoHeight()[PrototypeUi::Text(Wealth, 22)]
				]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
				[
					PrototypeUi::Button(FText::FromString(TEXT("В КРЕСЛО")), true, [this]() { HandlePick(FCabinPick()); })
				]
			]
			+ SVerticalBox::Slot().FillHeight(1.f).Padding(0.f, 8.f, 0.f, 0.f)
			[
				SNew(SOverlay)
				+ SOverlay::Slot()[SNew(SHelmWidget).Garden(GardenPtr).Visibility(ShowFor(ECabinFocus::Helm))]
				+ SOverlay::Slot()[SAssignNew(GardenWindow, SGardenWidget).Garden(GardenPtr).Visibility(ShowFor(ECabinFocus::Garden))]
				+ SOverlay::Slot()[SNew(SBox).Visibility(ShowFor(ECabinFocus::Comms))[MakeComms()]]
			]
		];
}

TSharedRef<SWidget> SCabinWidget::MakeComms() const
{
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().Padding(8.f)[PrototypeUi::Text(FText::FromString(TEXT("Клан: скоро")), 26)]
		+ SVerticalBox::Slot().AutoHeight().Padding(8.f)
		[
			PrototypeUi::Text(FText::FromString(TEXT("Рация пока ловит только шум звёзд. Здесь можно будет переговариваться со своим кланом")), 20)
		];
}
