// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "KingdomNPC.generated.h"

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnNpcDialogueEvent, bool, bSuccess, const FString&, ReplyText);

/**
 * Placeable AI Kingdom NPC actor backed by PostgreSQL `public.npcs`.
 */
UCLASS(Blueprintable)
class AIKINGDOM_API AKingdomNPC : public AActor
{
	GENERATED_BODY()

public:
	AKingdomNPC();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AI Kingdom|NPC")
	int32 NpcId = 1;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AI Kingdom|NPC")
	FString NpcName = TEXT("MAX");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AI Kingdom|NPC")
	FString NpcRole = TEXT("Royal AI Architect (Labrador)");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AI Kingdom|NPC")
	FString Mood = TEXT("Eager");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AI Kingdom|NPC")
	FString LocationName = TEXT("Royal Workshop");

	UPROPERTY(BlueprintAssignable, Category = "AI Kingdom|NPC")
	FOnNpcDialogueEvent OnNpcDialogueReceived;

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|NPC")
	void SyncNpcToBackend();

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|NPC")
	void Interact(const FString& PlayerMessage);

protected:
	virtual void BeginPlay() override;

private:
	UFUNCTION()
	void HandleNpcInteracted(bool bSuccess, const FString& ResponseJson);
};
