// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "Templates/Function.h"

/**
 * Core HTTP bridge connecting Unreal Engine AIKingdom to the local
 * AI Kingdom FastAPI backend (127.0.0.1:8010) and MAX Agent API (127.0.0.1:8000).
 */
class AIKINGDOM_API KingdomCore
{
public:
	using FApiCallback = TFunction<void(bool /*bSuccess*/, const FString& /*ResponseBody*/)>;

	KingdomCore();
	~KingdomCore();

	void SetBackendUrl(const FString& InUrl);
	void SetMaxApiUrl(const FString& InUrl);

	const FString& GetBackendUrl() const { return BackendUrl; }
	const FString& GetMaxApiUrl() const { return MaxApiUrl; }

	void CheckBackendHealth(FApiCallback OnComplete) const;
	void CreateKingdomTask(const FString& Title, const FString& Description, FApiCallback OnComplete) const;
	void FetchWorldState(FApiCallback OnComplete) const;
	void AdvanceWorldTick(FApiCallback OnComplete) const;
	void FetchNpcs(FApiCallback OnComplete) const;
	void SeedStarterNpcs(FApiCallback OnComplete) const;
	void InteractWithNpc(int32 NpcId, const FString& Message, FApiCallback OnComplete) const;
	void UpsertNpc(const FString& Name, const FString& Role, const FString& Mood, const FString& Location, FApiCallback OnComplete) const;
	void AskMaxAgent(const FString& Prompt, FApiCallback OnComplete) const;
	void FetchMaxStatus(FApiCallback OnComplete) const;

private:
	void SendJsonRequest(const FString& Verb, const FString& Url, const FString& JsonBody, FApiCallback OnComplete) const;

	FString BackendUrl = TEXT("http://127.0.0.1:8010");
	FString MaxApiUrl = TEXT("http://127.0.0.1:8000");
};
