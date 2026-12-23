#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "IceCream.generated.h"

class UMaterialInterface;
class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;

/** Мороженое: вафельный рожок и три шарика из стандартных фигур движка. Ноль актора — остриё рожка. */
UCLASS()
class PLANTSCOLLECTGAME_API AIceCream : public AActor
{
	GENERATED_BODY()

public:
	AIceCream();

	virtual void OnConstruction(const FTransform& Transform) override;

private:
	/** Создаёт часть мороженого. Размеры в сантиметрах. */
	UStaticMeshComponent* CreatePart(FName PartName, UStaticMesh* PartMesh, float Diameter, float Height, float CenterZ);

	void Paint(UStaticMeshComponent* Part, const FLinearColor& Color);

	UPROPERTY(VisibleAnywhere, Category = "IceCream")
	TObjectPtr<USceneComponent> SceneRoot;

	UPROPERTY(VisibleAnywhere, Category = "IceCream")
	TObjectPtr<UStaticMeshComponent> ConePart;

	UPROPERTY(VisibleAnywhere, Category = "IceCream")
	TObjectPtr<UStaticMeshComponent> VanillaScoop;

	UPROPERTY(VisibleAnywhere, Category = "IceCream")
	TObjectPtr<UStaticMeshComponent> StrawberryScoop;

	UPROPERTY(VisibleAnywhere, Category = "IceCream")
	TObjectPtr<UStaticMeshComponent> ChocolateScoop;

	UPROPERTY()
	TObjectPtr<UMaterialInterface> BaseMaterial;
};
