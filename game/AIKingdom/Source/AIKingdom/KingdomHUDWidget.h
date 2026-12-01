// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "KingdomBridgeSubsystem.h"
#include "KingdomHUDWidget.generated.h"

/**
 * Base UUserWidget for AI Kingdom HUDs, exposing live world state updates
 * and MAX Developer replies directly to UMG Widget Blueprints.
 */
UCLASS(Abstract, Blueprintable)
class AIKINGDOM_API UKingdomHUDWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	UPROPERTY(BlueprintReadOnly, Category = "AI Kingdom|HUD")
	FKingdomWorldInfo LatestWorldInfo;

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|HUD")
	void BindToKingdomBridge();

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|HUD")
	void RequestWorldRefresh();

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|HUD")
	void SendPromptToMax(const FString& Prompt);

	UFUNCTION(BlueprintImplementableEvent, Category = "AI Kingdom|HUD")
	void OnWorldHudRefreshed(bool bSuccess, const FKingdomWorldInfo& WorldInfo);

	UFUNCTION(BlueprintImplementableEvent, Category = "AI Kingdom|HUD")
	void OnMaxHudReply(bool bSuccess, const FString& ResponseJson);

protected:
	virtual void NativeConstruct() override;

private:
	UFUNCTION()
	void HandleWorldInfoUpdated(bool bSuccess, const FKingdomWorldInfo& WorldInfo);

	UFUNCTION()
	void HandleMaxResponded(bool bSuccess, const FString& ResponseJson);
};
