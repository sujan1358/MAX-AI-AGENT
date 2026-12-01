// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "KingdomCore.h"
#include "KingdomBridgeSubsystem.generated.h"

USTRUCT(BlueprintType)
struct FKingdomWorldInfo
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "AI Kingdom|World")
	FString KingdomName = TEXT("AI Kingdom");

	UPROPERTY(BlueprintReadOnly, Category = "AI Kingdom|World")
	int32 Day = 1;

	UPROPERTY(BlueprintReadOnly, Category = "AI Kingdom|World")
	FString TimeOfDay = TEXT("Morning");

	UPROPERTY(BlueprintReadOnly, Category = "AI Kingdom|World")
	int32 Prosperity = 50;

	UPROPERTY(BlueprintReadOnly, Category = "AI Kingdom|World")
	int32 Treasury = 1000;

	UPROPERTY(BlueprintReadOnly, Category = "AI Kingdom|World")
	FString AlertLevel = TEXT("Peaceful");
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnKingdomApiResponse, bool, bSuccess, const FString&, ResponseJson);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnWorldInfoParsed, bool, bSuccess, const FKingdomWorldInfo&, WorldInfo);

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

	UPROPERTY(BlueprintAssignable, Category = "AI Kingdom|World")
	FOnKingdomApiResponse OnWorldStateReceived;

	UPROPERTY(BlueprintAssignable, Category = "AI Kingdom|World")
	FOnWorldInfoParsed OnWorldInfoUpdated;

	UPROPERTY(BlueprintAssignable, Category = "AI Kingdom|World")
	FOnKingdomApiResponse OnNpcsReceived;

	UPROPERTY(BlueprintAssignable, Category = "AI Kingdom|World")
	FOnKingdomApiResponse OnNpcUpserted;

	UPROPERTY(BlueprintAssignable, Category = "AI Kingdom|World")
	FOnKingdomApiResponse OnNpcInteracted;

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

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|World")
	void FetchWorldState();

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|World")
	void AdvanceWorldTick();

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|World")
	void FetchNpcs();

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|World")
	void SeedStarterNpcs();

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|World")
	void InteractWithNpc(int32 NpcId, const FString& Message);

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|World")
	void UpsertNpc(const FString& Name, const FString& Role, const FString& Mood, const FString& Location);

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|MAX")
	void AskMaxAgent(const FString& Prompt);

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|MAX")
	void FetchMaxStatus();

private:
	KingdomCore CoreBridge;
};
