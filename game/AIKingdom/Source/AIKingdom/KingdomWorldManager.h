// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "KingdomWorldManager.generated.h"

class UKingdomBridgeSubsystem;

/**
 * Placeable level manager actor that connects the Unreal level to
 * the AI Kingdom backend (world_state, npcs, tasks) and MAX Agent on BeginPlay.
 */
UCLASS(Blueprintable)
class AIKINGDOM_API AKingdomWorldManager : public AActor
{
	GENERATED_BODY()

public:
	AKingdomWorldManager();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AI Kingdom|Config")
	FString BackendUrl = TEXT("http://127.0.0.1:8010");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AI Kingdom|Config")
	FString MaxApiUrl = TEXT("http://127.0.0.1:8000");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AI Kingdom|Config")
	bool bSyncOnBeginPlay = true;

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|World")
	void RefreshKingdomFromBackend();

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|MAX")
	void AskMaxFromWorld(const FString& Prompt);

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|World")
	void SubmitKingdomTask(const FString& Title, const FString& Description);

protected:
	virtual void BeginPlay() override;

private:
	UKingdomBridgeSubsystem* GetBridge() const;

	UFUNCTION()
	void HandleHealthChecked(bool bSuccess, const FString& ResponseJson);

	UFUNCTION()
	void HandleWorldStateReceived(bool bSuccess, const FString& ResponseJson);

	UFUNCTION()
	void HandleNpcsReceived(bool bSuccess, const FString& ResponseJson);

	UFUNCTION()
	void HandleMaxResponded(bool bSuccess, const FString& ResponseJson);
};
