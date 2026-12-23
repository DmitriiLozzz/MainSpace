#include "IceCream.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

// Эти числа читает Tools/checks/check_icecream.py.
namespace IceCreamSize
{
	// Сторона куба, в который вписаны фигуры /Engine/BasicShapes, см.
	constexpr float BasicShape = 100.0f;

	constexpr float ConeDiameter = 7.0f;
	constexpr float ConeHeight = 15.0f;
	constexpr float ConeCenterZ = 7.5f;

	constexpr float ScoopDiameter = 7.5f;
	constexpr float VanillaCenterZ = 16.0f;
	constexpr float StrawberryCenterZ = 21.25f;
	constexpr float ChocolateCenterZ = 26.25f;
}

namespace IceCreamColor
{
	const FLinearColor Wafer(0.45f, 0.22f, 0.05f);
	const FLinearColor Vanilla(0.90f, 0.75f, 0.35f);
	const FLinearColor Strawberry(0.80f, 0.08f, 0.15f);
	const FLinearColor Chocolate(0.08f, 0.03f, 0.01f);
}

AIceCream::AIceCream()
{
	PrimaryActorTick.bCanEverTick = false;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> ConeFinder(TEXT("/Engine/BasicShapes/Cone.Cone"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> MaterialFinder(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));

	BaseMaterial = MaterialFinder.Object;

	SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
	SetRootComponent(SceneRoot);

	using namespace IceCreamSize;
	ConePart = CreatePart(TEXT("Cone"), ConeFinder.Object, ConeDiameter, ConeHeight, ConeCenterZ);
	VanillaScoop = CreatePart(TEXT("VanillaScoop"), SphereFinder.Object, ScoopDiameter, ScoopDiameter, VanillaCenterZ);
	StrawberryScoop = CreatePart(TEXT("StrawberryScoop"), SphereFinder.Object, ScoopDiameter, ScoopDiameter, StrawberryCenterZ);
	ChocolateScoop = CreatePart(TEXT("ChocolateScoop"), SphereFinder.Object, ScoopDiameter, ScoopDiameter, ChocolateCenterZ);

	// Конус движка стоит остриём вверх, рожку нужно остриём вниз.
	ConePart->SetRelativeRotation(FRotator(0.0f, 0.0f, 180.0f));
}

void AIceCream::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);

	// Здесь, а не в BeginPlay: цвета должны быть видны в редакторе без запуска игры.
	Paint(ConePart, IceCreamColor::Wafer);
	Paint(VanillaScoop, IceCreamColor::Vanilla);
	Paint(StrawberryScoop, IceCreamColor::Strawberry);
	Paint(ChocolateScoop, IceCreamColor::Chocolate);
}

UStaticMeshComponent* AIceCream::CreatePart(FName PartName, UStaticMesh* PartMesh, float Diameter, float Height, float CenterZ)
{
	UStaticMeshComponent* Part = CreateDefaultSubobject<UStaticMeshComponent>(PartName);
	Part->SetupAttachment(SceneRoot);
	Part->SetStaticMesh(PartMesh);
	Part->SetRelativeLocation(FVector(0.0f, 0.0f, CenterZ));
	Part->SetRelativeScale3D(FVector(Diameter, Diameter, Height) / IceCreamSize::BasicShape);
	return Part;
}

void AIceCream::Paint(UStaticMeshComponent* Part, const FLinearColor& Color)
{
	if (UMaterialInstanceDynamic* Material = Part->CreateDynamicMaterialInstance(0, BaseMaterial))
	{
		Material->SetVectorParameterValue(TEXT("Color"), Color);
	}
}
