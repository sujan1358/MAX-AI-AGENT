// Fill out your copyright notice in the Description page of Project Settings.

#include "KingdomCore.h"

#include "Dom/JsonObject.h"
#include "HttpModule.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

KingdomCore::KingdomCore() = default;

KingdomCore::~KingdomCore() = default;

void KingdomCore::SetBackendUrl(const FString& InUrl)
{
	if (!InUrl.IsEmpty())
	{
		BackendUrl = InUrl;
	}
}

void KingdomCore::SetMaxApiUrl(const FString& InUrl)
{
	if (!InUrl.IsEmpty())
	{
		MaxApiUrl = InUrl;
	}
}

void KingdomCore::CheckBackendHealth(FApiCallback OnComplete) const
{
	SendJsonRequest(TEXT("GET"), BackendUrl + TEXT("/health"), TEXT(""), MoveTemp(OnComplete));
}

void KingdomCore::CreateKingdomTask(const FString& Title, const FString& Description, FApiCallback OnComplete) const
{
	TSharedRef<FJsonObject> Payload = MakeShared<FJsonObject>();
	Payload->SetStringField(TEXT("title"), Title);
	Payload->SetStringField(TEXT("description"), Description);
	Payload->SetNumberField(TEXT("assigned_agent_id"), 1);

	FString Body;
	TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&Body);
	FJsonSerializer::Serialize(Payload, Writer);

	SendJsonRequest(TEXT("POST"), BackendUrl + TEXT("/tasks"), Body, MoveTemp(OnComplete));
}

void KingdomCore::FetchWorldState(FApiCallback OnComplete) const
{
	SendJsonRequest(TEXT("GET"), BackendUrl + TEXT("/world"), TEXT(""), MoveTemp(OnComplete));
}

void KingdomCore::AdvanceWorldTick(FApiCallback OnComplete) const
{
	SendJsonRequest(TEXT("POST"), BackendUrl + TEXT("/world/tick"), TEXT("{}"), MoveTemp(OnComplete));
}

void KingdomCore::FetchNpcs(FApiCallback OnComplete) const
{
	SendJsonRequest(TEXT("GET"), BackendUrl + TEXT("/npcs"), TEXT(""), MoveTemp(OnComplete));
}

void KingdomCore::SeedStarterNpcs(FApiCallback OnComplete) const
{
	SendJsonRequest(TEXT("POST"), BackendUrl + TEXT("/npcs/seed"), TEXT("{}"), MoveTemp(OnComplete));
}

void KingdomCore::InteractWithNpc(int32 NpcId, const FString& Message, FApiCallback OnComplete) const
{
	TSharedRef<FJsonObject> Payload = MakeShared<FJsonObject>();
	Payload->SetStringField(TEXT("message"), Message);

	FString Body;
	TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&Body);
	FJsonSerializer::Serialize(Payload, Writer);

	const FString Url = FString::Printf(TEXT("%s/npcs/%d/interact"), *BackendUrl, NpcId);
	SendJsonRequest(TEXT("POST"), Url, Body, MoveTemp(OnComplete));
}

void KingdomCore::UpsertNpc(
	const FString& Name,
	const FString& Role,
	const FString& Mood,
	const FString& Location,
	FApiCallback OnComplete) const
{
	TSharedRef<FJsonObject> Payload = MakeShared<FJsonObject>();
	Payload->SetStringField(TEXT("name"), Name);
	Payload->SetStringField(TEXT("role"), Role);
	Payload->SetStringField(TEXT("mood"), Mood);
	Payload->SetStringField(TEXT("location"), Location);

	FString Body;
	TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&Body);
	FJsonSerializer::Serialize(Payload, Writer);

	SendJsonRequest(TEXT("POST"), BackendUrl + TEXT("/npcs"), Body, MoveTemp(OnComplete));
}

void KingdomCore::AskMaxAgent(const FString& Prompt, FApiCallback OnComplete) const
{
	TSharedRef<FJsonObject> Payload = MakeShared<FJsonObject>();
	Payload->SetStringField(TEXT("prompt"), Prompt);

	FString Body;
	TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&Body);
	FJsonSerializer::Serialize(Payload, Writer);

	SendJsonRequest(TEXT("POST"), MaxApiUrl + TEXT("/v1/max/ask"), Body, MoveTemp(OnComplete));
}

void KingdomCore::FetchMaxStatus(FApiCallback OnComplete) const
{
	SendJsonRequest(TEXT("GET"), MaxApiUrl + TEXT("/v1/max/status"), TEXT(""), MoveTemp(OnComplete));
}

void KingdomCore::SendJsonRequest(
	const FString& Verb,
	const FString& Url,
	const FString& JsonBody,
	FApiCallback OnComplete) const
{
	TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Request = FHttpModule::Get().CreateRequest();
	Request->SetURL(Url);
	Request->SetVerb(Verb);
	Request->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
	Request->SetTimeout(15.0f);

	if (!JsonBody.IsEmpty())
	{
		Request->SetContentAsString(JsonBody);
	}

	Request->OnProcessRequestComplete().BindLambda(
		[Callback = MoveTemp(OnComplete)](FHttpRequestPtr /*Req*/, FHttpResponsePtr Resp, bool bConnected)
		{
			const bool bOk = bConnected && Resp.IsValid() && EHttpResponseCodes::IsOk(Resp->GetResponseCode());
			const FString Content = Resp.IsValid() ? Resp->GetContentAsString() : TEXT("Connection failed");
			if (Callback)
			{
				Callback(bOk, Content);
			}
		});

	Request->ProcessRequest();
}
