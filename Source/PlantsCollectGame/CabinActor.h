#pragma once

#include "CoreMinimal.h"
#include "CabinRules.h"
#include "GameFramework/Actor.h"
#include "CabinActor.generated.h"

class UCameraComponent;
class ULightComponent;
class UGardenSubsystem;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UTexture;

/** Plant in a pot of the cabin. */
USTRUCT()
struct FCabinPlant
{
	GENERATED_BODY()

	UPROPERTY() TObjectPtr<USceneComponent> Pivot;
	UPROPERTY() TObjectPtr<USceneComponent> HeadPivot;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Parts;

	int32 Species = INDEX_NONE;	// INDEX_NONE for an empty pot.
	double FullScale = 1.0;
	double ShownScale = 0.0;
};

/**
 * The captain's cabin, the hub of the game. The camera sits in the chair and rides to the helm, the garden or the radio.
 * Hidden together with its lights while a battle runs.
 */
UCLASS()
class ACabinActor : public AActor
{
	GENERATED_BODY()

public:
	/** Far from the arena, which is built around the world origin. */
	static const FVector Place;

	ACabinActor();
	virtual void Tick(float DeltaSeconds) override;

	void SetFocus(ECabinFocus NewFocus);
	ECabinFocus GetFocus() const { return Motion.Focus; }
	bool IsMoving() const { return Motion.IsMoving(); }

	/** Which window is on the screen and how far it has come out, 0..1. */
	ECabinFocus GetWindow() const { return Motion.Window; }
	double GetWindowOpen() const { return Motion.WindowOpen; }

	/** Meaning of a tap, given as a world ray. */
	FCabinPick Pick(const FVector& Origin, const FVector& Direction) const;

	/** World point where the name of a thing is shown. */
	FVector GetLabelPoint(ECabinFocus Item) const;

	/** True if some models are not imported yet. The cabin works without them. */
	bool HasMissingModels() const { return bMissingModels; }

protected:
	virtual void BeginPlay() override;

private:
	UStaticMeshComponent* AddPart(UStaticMesh* Mesh, USceneComponent* Parent, const FTransform& Transform);
	UStaticMeshComponent* AddPainted(EModelShape Shape, USceneComponent* Parent, const FTransform& Transform, const FLinearColor& Color, bool bGlow);
	USceneComponent* AddPivot(USceneComponent* Parent, const FVector& Location, const FRotator& Rotation);
	UStaticMesh* FindMesh(EModelShape Shape) const;
	void BuildModels();
	void BuildSpace();
	void AddPlanet(const FVector& Center, double Radius, const FLinearColor& Color, const FLinearColor& RingColor, const FVector& RingNormal, int32 Segments);
	void SetShown(bool bNewShown);
	void UpdateCamera();
	void UpdateWheel(float DeltaSeconds);
	void UpdatePlants();
	void RebuildPlant(int32 Pot, int32 Species);

	UPROPERTY() TObjectPtr<UCameraComponent> Camera;
	UPROPERTY() TArray<TObjectPtr<ULightComponent>> Lights;

	UPROPERTY() TObjectPtr<UStaticMesh> CubeMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> SphereMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> ConeMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> CylinderMesh;
	UPROPERTY() TObjectPtr<UMaterialInterface> BaseMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> GlowMaterial;
	UPROPERTY() TObjectPtr<UTexture> WhiteTexture;

	UPROPERTY() TObjectPtr<UStaticMeshComponent> Wheel;
	UPROPERTY() TArray<FCabinPlant> Plants;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> Materials;	// One for every colour.
	TArray<FLinearColor> MaterialColors;	// Alpha is 1 for glow, matches Materials.

	TWeakObjectPtr<UGardenSubsystem> Garden;
	FCabinMotion Motion;
	double WheelTurn = 1.0;	// Progress of a full turn, 1 when done.
	bool bShown = true;
	bool bMissingModels = false;
};
