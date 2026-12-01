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
