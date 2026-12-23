#include "CabinActor.h"

#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/LightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GardenRules.h"
#include "GardenSubsystem.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Math/RandomStream.h"
#include "Math/RotationMatrix.h"
#include "UObject/ConstructorHelpers.h"

static_assert(CabinRules::PotCount == GardenRules::PotCount, "Every pot of the garden needs a place on the rack");

// Named, because the engine may glue several .cpp files together.
namespace CabinScene
{
	constexpr double MeshSize = 100.0;	// Engine primitives are 100 units across.
	constexpr double WheelTurnTime = 1.1;
	constexpr double PlantNeck = 20.0;	// Heads sway around this point.

	// Look of the light. No shadows: the cabin is a closed box.
	constexpr float KeyIntensity = 2.0f;
	constexpr float FillIntensity = 1.6f;
	constexpr float LanternIntensity = 1.4f;
	const FLinearColor KeyColor(1.f, 0.93f, 0.82f);
	const FLinearColor FillColor(0.8f, 0.88f, 1.f);
	const FLinearColor LanternColor(1.f, 0.62f, 0.22f);

	const TCHAR* const Models[] = { TEXT("Shell"), TEXT("Helm"), TEXT("Garden"), TEXT("Comms") };

	UStaticMesh* LoadModel(const TCHAR* Name)
	{
		const FString Path = FString::Printf(TEXT("/Game/Cabin/SM_Cabin_%s.SM_Cabin_%s"), Name, Name);
		return LoadObject<UStaticMesh>(nullptr, *Path);
	}
}

const FVector ACabinActor::Place(0.0, 0.0, -200000.0);

ACabinActor::ACabinActor()
{
	PrimaryActorTick.bCanEverTick = true;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(RootComponent);
	Camera->bConstrainAspectRatio = false;
	// Fixed exposure, the same as in the arena.
	Camera->PostProcessSettings.bOverride_AutoExposureMinBrightness = true;
	Camera->PostProcessSettings.bOverride_AutoExposureMaxBrightness = true;
	Camera->PostProcessSettings.AutoExposureMinBrightness = 1.f;
	Camera->PostProcessSettings.AutoExposureMaxBrightness = 1.f;

	UDirectionalLightComponent* Key = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Key"));
	Key->SetupAttachment(RootComponent);
	Key->SetMobility(EComponentMobility::Movable);
	Key->SetRelativeRotation(FRotator(-28.0, 22.0, 0.0));
	Key->SetIntensity(CabinScene::KeyIntensity);
	Key->SetLightColor(CabinScene::KeyColor);
	Key->CastShadows = false;
	Lights.Add(Key);

	const auto AddLamp = [this](const TCHAR* Name, const FVector& Location, float Radius, float Intensity, const FLinearColor& Color)
	{
		UPointLightComponent* Lamp = CreateDefaultSubobject<UPointLightComponent>(Name);
		Lamp->SetupAttachment(RootComponent);
		Lamp->SetMobility(EComponentMobility::Movable);
		Lamp->SetRelativeLocation(Location);
		// Without the inverse square law the intensity is a plain brightness scale, like that of the key light.
		Lamp->SetUseInverseSquaredFalloff(false);
		Lamp->SetLightFalloffExponent(2.f);
		Lamp->SetAttenuationRadius(Radius);
		Lamp->SetIntensity(Intensity);
		Lamp->SetLightColor(Color);
		Lamp->CastShadows = false;
		Lights.Add(Lamp);
	};
	AddLamp(TEXT("Fill"), FVector(20.0, 0.0, 130.0), 650.f, CabinScene::FillIntensity, CabinScene::FillColor);
	AddLamp(TEXT("LanternLeft"), FVector(160.0, -102.0, 262.0), 280.f, CabinScene::LanternIntensity, CabinScene::LanternColor);
	AddLamp(TEXT("LanternRight"), FVector(160.0, 102.0, 262.0), 280.f, CabinScene::LanternIntensity, CabinScene::LanternColor);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cone(TEXT("/Engine/BasicShapes/Cone.Cone"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cylinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Material(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	// The engine's translucent widget material: unlit and tinted.
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Translucent(TEXT("/Engine/EngineMaterials/Widget3DPassThrough_Translucent.Widget3DPassThrough_Translucent"));
	static ConstructorHelpers::FObjectFinder<UTexture> White(TEXT("/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture"));
	CubeMesh = Cube.Object;
	SphereMesh = Sphere.Object;
	ConeMesh = Cone.Object;
	CylinderMesh = Cylinder.Object;
	BaseMaterial = Material.Object;
	GlowMaterial = Translucent.Object;
	WhiteTexture = White.Object;
}

void ACabinActor::BeginPlay()
{
	Super::BeginPlay();
	Garden = GetGameInstance()->GetSubsystem<UGardenSubsystem>();

	BuildModels();
	BuildSpace();
	for (const CabinLayout::FPot& Pot : CabinLayout::Pots)
	{
		FCabinPlant Plant;
		Plant.Pivot = AddPivot(RootComponent, Pot.Soil, FRotator(0.0, Pot.Yaw, 0.0));
		Plant.HeadPivot = AddPivot(Plant.Pivot, FVector(0.0, 0.0, CabinScene::PlantNeck), FRotator::ZeroRotator);
		Plants.Add(Plant);
	}
	UpdatePlants();
	UpdateCamera();
}

void ACabinActor::BuildModels()
{
	// Loaded by path at the start of the game: the importer may have just created these files.
	for (const TCHAR* Name : CabinScene::Models)
	{
		if (UStaticMesh* Mesh = CabinScene::LoadModel(Name))
		{
			AddPart(Mesh, RootComponent, FTransform::Identity);
		}
		else
		{
			bMissingModels = true;
		}
	}
	if (UStaticMesh* Mesh = CabinScene::LoadModel(TEXT("Wheel")))
	{
		Wheel = AddPart(Mesh, RootComponent, FTransform(CabinLayout::WheelAxis));
	}
	else
	{
		bMissingModels = true;
	}
}

UStaticMeshComponent* ACabinActor::AddPart(UStaticMesh* Mesh, USceneComponent* Parent, const FTransform& Transform)
{
	UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
	Part->SetMobility(EComponentMobility::Movable);
	Part->SetStaticMesh(Mesh);
	Part->SetCastShadow(false);
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->SetupAttachment(Parent);
	Part->SetRelativeTransform(Transform);
	Part->RegisterComponent();
	return Part;
}

UStaticMeshComponent* ACabinActor::AddPainted(EModelShape Shape, USceneComponent* Parent, const FTransform& Transform, const FLinearColor& Color, bool bGlow)
{
	// There are hundreds of parts but few colours, so materials are shared.
	const FLinearColor ColorKey(Color.R, Color.G, Color.B, bGlow ? 1.f : 0.f);
	int32 Index = MaterialColors.Find(ColorKey);
	if (Index == INDEX_NONE)
	{
		UMaterialInstanceDynamic* Paint = UMaterialInstanceDynamic::Create(bGlow && GlowMaterial ? GlowMaterial : BaseMaterial, this);
		// Each material reads only its own parameters.
		Paint->SetVectorParameterValue(TEXT("Color"), Color);
		Paint->SetVectorParameterValue(TEXT("TintColorAndOpacity"), FLinearColor(Color.R, Color.G, Color.B, 1.f));
		Paint->SetTextureParameterValue(TEXT("SlateUI"), WhiteTexture);
		Paint->SetScalarParameterValue(TEXT("OpacityFromTexture"), 0.f);
		Index = MaterialColors.Add(ColorKey);
		Materials.Add(Paint);
	}
	UStaticMeshComponent* Part = AddPart(FindMesh(Shape), Parent, Transform);
	Part->SetMaterial(0, Materials[Index]);
	return Part;
}

USceneComponent* ACabinActor::AddPivot(USceneComponent* Parent, const FVector& Location, const FRotator& Rotation)
{
	USceneComponent* Pivot = NewObject<USceneComponent>(this);
	Pivot->SetMobility(EComponentMobility::Movable);
	Pivot->SetupAttachment(Parent);
	Pivot->SetRelativeLocationAndRotation(Location, Rotation);
	Pivot->RegisterComponent();
	return Pivot;
}

UStaticMesh* ACabinActor::FindMesh(EModelShape Shape) const
{
	switch (Shape)
	{
	case EModelShape::Cube: return CubeMesh;
	case EModelShape::Cone: return ConeMesh;
	case EModelShape::Cylinder: return CylinderMesh;
	default: return SphereMesh;
	}
}

void ACabinActor::BuildSpace()
{
	// The sky behind the window, further than every star.
	AddPainted(EModelShape::Cube, RootComponent, FTransform(FQuat::Identity, FVector(4200.0, 0.0, 200.0), FVector(0.1, 120.0, 90.0)), FLinearColor(0.022f, 0.035f, 0.17f), true);

	FRandomStream Random(11);
	const FLinearColor StarColors[] = { FLinearColor(1.f, 1.f, 1.f), FLinearColor(0.6f, 0.8f, 1.f), FLinearColor(1.f, 0.8f, 0.6f) };
	for (int32 Star = 0; Star < 60; ++Star)
	{
		const FVector Spot(3000.0, Random.FRandRange(-1700.f, 1700.f), Random.FRandRange(-500.f, 1800.f));
		const FVector Size(Random.FRandRange(0.06f, 0.17f));
		AddPainted(EModelShape::Sphere, RootComponent, FTransform(FQuat::Identity, Spot, Size), StarColors[Star % 3], true);
	}

	AddPlanet(FVector(2700.0, 220.0, 650.0), 260.0, FLinearColor(0.72f, 0.2f, 0.68f), FLinearColor(0.95f, 0.5f, 0.3f), FVector(-0.65, 0.42, 0.63), 32);
	AddPlanet(FVector(2800.0, -580.0, 920.0), 80.0, FLinearColor(0.2f, 0.6f, 0.85f), FLinearColor(0.15f, 0.4f, 0.6f), FVector(-0.6, 0.45, 0.66), 20);
}

void ACabinActor::AddPlanet(const FVector& Center, double Radius, const FLinearColor& Color, const FLinearColor& RingColor, const FVector& RingNormal, int32 Segments)
{
	AddPainted(EModelShape::Sphere, RootComponent, FTransform(FQuat::Identity, Center, FVector(Radius * 2.0 / CabinScene::MeshSize)), Color, false);

	// A flat ring made of short planks.
	const double Inner = Radius * 1.3;
	const double Outer = Radius * 1.85;
	const FVector Normal = RingNormal.GetSafeNormal();
	const FVector Side = FVector::CrossProduct(Normal, FVector::UpVector).GetSafeNormal();
	const FVector Other = FVector::CrossProduct(Normal, Side);
	const FVector Size(Outer - Inner, 2.0 * Outer * FMath::Tan(UE_DOUBLE_PI / Segments), Radius * 0.03);
	for (int32 Segment = 0; Segment < Segments; ++Segment)
	{
		const double Angle = 2.0 * UE_DOUBLE_PI * Segment / Segments;
		const FVector Out = Side * FMath::Cos(Angle) + Other * FMath::Sin(Angle);
		const FQuat Turn = FRotationMatrix::MakeFromZX(Normal, Out).ToQuat();
		AddPainted(EModelShape::Cube, RootComponent, FTransform(Turn, Center + Out * ((Inner + Outer) / 2.0), Size / CabinScene::MeshSize), RingColor, false);
	}
}

void ACabinActor::SetShown(bool bNewShown)
{
	bShown = bNewShown;
	// A battle always ends in the captain's chair.
	Motion = FCabinMotion();
	WheelTurn = 1.0;
	SetActorHiddenInGame(!bShown);
	// Hiding an actor does not turn its lights off.
	for (const TObjectPtr<ULightComponent>& Lamp : Lights)
	{
		Lamp->SetVisibility(bShown);
	}
}

void ACabinActor::SetFocus(ECabinFocus NewFocus)
{
	if (NewFocus == ECabinFocus::Helm && Motion.Focus != NewFocus && WheelTurn >= 1.0)
	{
		WheelTurn = 0.0;
	}
	Motion.Go(NewFocus);
}

FCabinPick ACabinActor::Pick(const FVector& Origin, const FVector& Direction) const
{
	return CabinRules::Pick(Motion.Focus, Origin - GetActorLocation(), Direction);
}

FVector ACabinActor::GetLabelPoint(ECabinFocus Item) const
{
	const CabinLayout::FClickBox& Box = CabinRules::BoxOf(Item);
	return GetActorLocation() + Box.Center + FVector(0.0, 0.0, Box.HalfSize.Z + 6.0);
}

void ACabinActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const bool bInBattle = Garden.IsValid() && Garden->GetBattle() != nullptr;
	if (bShown == bInBattle)
	{
		SetShown(!bInBattle);
	}
	if (!bShown)
	{
		return;
	}
	// The arena takes the view for a battle.
	APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (Player && Player->GetViewTarget() != this)
	{
		Player->SetViewTarget(this);
	}
	Motion.Advance(DeltaSeconds);
	UpdateCamera();
	UpdateWheel(DeltaSeconds);
	UpdatePlants();
}

void ACabinActor::UpdateCamera()
{
	double Aspect = CabinLayout::ReferenceAspect;
	if (UGameViewportClient* Viewport = GetWorld()->GetGameViewport())
	{
		FVector2D Pixels(0.0, 0.0);
		Viewport->GetViewportSize(Pixels);
		if (Pixels.X >= 1.0 && Pixels.Y >= 1.0)
		{
			Aspect = Pixels.X / Pixels.Y;
		}
	}
	const FVector Way = Motion.Current.Target - Motion.Current.Location;
	Camera->SetRelativeLocationAndRotation(Motion.Current.Location, Way.Rotation());
	Camera->SetFieldOfView(static_cast<float>(CabinRules::CameraFov(Motion.Current.FovH, Aspect, Camera->AspectRatio)));
}

void ACabinActor::UpdateWheel(float DeltaSeconds)
{
	if (!Wheel)
	{
		return;
	}
	WheelTurn = FMath::Min(1.0, WheelTurn + DeltaSeconds / CabinScene::WheelTurnTime);
	const double Sway = 4.0 * FMath::Sin(GetWorld()->GetTimeSeconds() * 0.9);
	Wheel->SetRelativeRotation(FRotator(0.0, 0.0, Sway + 360.0 * CabinRules::Smooth(WheelTurn)));
}

void ACabinActor::UpdatePlants()
{
	if (!Garden.IsValid())
	{
		return;
	}
	const TArray<FGardenPlant>& Pots = Garden->GetState().Pots;
	const double Time = GetWorld()->GetTimeSeconds();
	for (int32 Pot = 0; Pot < Plants.Num(); ++Pot)
	{
		const bool bGrows = Pots.IsValidIndex(Pot) && Pots[Pot].bOccupied;
		const int32 Species = bGrows ? Pots[Pot].Species : INDEX_NONE;
		if (Plants[Pot].Species != Species)
		{
			RebuildPlant(Pot, Species);
		}
		if (!bGrows)
		{
			continue;
		}
		FCabinPlant& Plant = Plants[Pot];
		const double Scale = Plant.FullScale * CabinRules::GrowthScale(Pots[Pot].Growth);
		if (FMath::Abs(Plant.ShownScale - Scale) > 0.001)
		{
			Plant.ShownScale = Scale;
			Plant.Pivot->SetRelativeScale3D(FVector(Scale));
		}
		const double Phase = Time + Pot * 0.9;
		Plant.HeadPivot->SetRelativeRotation(FQuat(FVector::ForwardVector, 0.05 * FMath::Sin(Phase * 2.0)) * FQuat(FVector::RightVector, 0.03 * FMath::Sin(Phase * 1.3)));
	}
}

void ACabinActor::RebuildPlant(int32 Pot, int32 Species)
{
	FCabinPlant& Plant = Plants[Pot];
	for (const TObjectPtr<UStaticMeshComponent>& Part : Plant.Parts)
	{
		Part->DestroyComponent();
	}
	Plant.Parts.Empty();
	Plant.Species = Species;
	Plant.ShownScale = 0.0;
	if (Species == INDEX_NONE)
	{
		return;
	}

	const TArray<FModelPart> Model = PlantModels::Build(Species, EBossKind::None);
	const FCabinPlantFit Fit = CabinRules::FitPlant(Model, CabinRules::IsUpperPot(Pot));
	Plant.FullScale = Fit.Scale;
	const CabinLayout::FPot& Spot = CabinLayout::Pots[Pot];
	Plant.Pivot->SetRelativeLocation(Spot.Soil + FRotator(0.0, Spot.Yaw, 0.0).Vector() * Fit.Shift);
	const FVector Neck(0.0, 0.0, CabinScene::PlantNeck);
	for (const FModelPart& Item : Model)
	{
		const FQuat Turn = FRotationMatrix::MakeFromZX(Item.Up, Item.Forward).ToQuat();
		const FVector Center = Item.Center - (Item.bHead ? Neck : FVector::ZeroVector);
		Plant.Parts.Add(AddPainted(Item.Shape, Item.bHead ? Plant.HeadPivot : Plant.Pivot, FTransform(Turn, Center, Item.Size / CabinScene::MeshSize), Item.Color, false));
	}
}
