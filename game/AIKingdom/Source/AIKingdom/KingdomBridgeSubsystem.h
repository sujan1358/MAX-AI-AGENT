// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "KingdomCore.h"
#include "KingdomBridgeSubsystem.generated.h"

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnKingdomApiResponse, bool, bSuccess, const FString&, ResponseJson);

/**
 * Blueprint-accessible Unreal GameInstanceSubsystem bridging AI Kingdom
 * gameplay/UI directly to the FastAPI backend (8010) and MAX API (8000).
 */
UCLASS()
class AIKINGDOM_API UKingdomBridgeSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;

	UPROPERTY(BlueprintAssignable, Category = "AI Kingdom|API")
	FOnKingdomApiResponse OnHealthChecked;

	UPROPERTY(BlueprintAssignable, Category = "AI Kingdom|API")
	FOnKingdomApiResponse OnTaskCreated;

	UPROPERTY(BlueprintAssignable, Category = "AI Kingdom|MAX")
	FOnKingdomApiResponse OnMaxResponded;

	UPROPERTY(BlueprintAssignable, Category = "AI Kingdom|MAX")
	FOnKingdomApiResponse OnMaxStatusReceived;

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|API")
	void ConfigureEndpoints(const FString& InBackendUrl, const FString& InMaxApiUrl);

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|API")
	void CheckBackendHealth();

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|API")
	void CreateKingdomTask(const FString& Title, const FString& Description);

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|MAX")
	void AskMaxAgent(const FString& Prompt);

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|MAX")
	void FetchMaxStatus();

private:
	KingdomCore CoreBridge;
};
