import os
import json
import uuid
import azure.functions as func
from datetime import datetime

from azure.ai.textanalytics import TextAnalyticsClient
from azure.core.credentials import AzureKeyCredential
from azure.data.tables import TableServiceClient

app = func.FunctionApp()

# ---------- Helpers ----------

def get_text_client():
    endpoint = ""
    key = ""
    return TextAnalyticsClient(endpoint, AzureKeyCredential(key))


def get_table_client():
    service = TableServiceClient.from_connection_string(
        ""
    )

    table_name = "FeedbackTable"
    table_client = service.get_table_client(table_name)

    # AUTO-CREATE TABLE (THIS FIXES YOUR ERROR)
    try:
        table_client.create_table()
    except Exception:
        pass  # table already exists

    return table_client


def analyze_sentiment(text):
    client = get_text_client()
    response = client.analyze_sentiment([text])[0]

    return {
        "sentiment": response.sentiment,
        "positive": response.confidence_scores.positive,
        "neutral": response.confidence_scores.neutral,
        "negative": response.confidence_scores.negative,
    }


# ---------- Azure Function ----------

@app.route(route="analyze_feedback", methods=["POST"], auth_level=func.AuthLevel.ANONYMOUS)
def analyze_feedback(req: func.HttpRequest) -> func.HttpResponse:
    try:
        body = req.get_json()
        feedback = body.get("feedback")

        if not feedback:
            return func.HttpResponse(
                "feedback field is required",
                status_code=400
            )

        sentiment = analyze_sentiment(feedback)

        table = get_table_client()

        entity = {
            "PartitionKey": "Feedback",
            "RowKey": str(uuid.uuid4()),
            "feedback": feedback,
            "sentiment": sentiment["sentiment"],
            "positive": sentiment["positive"],
            "neutral": sentiment["neutral"],
            "negative": sentiment["negative"],
            "timestamp": datetime.utcnow().isoformat()
        }

        table.create_entity(entity)

        return func.HttpResponse(
            json.dumps({
                "message": "Feedback analyzed & stored successfully",
                "result": sentiment
            }),
            status_code=200,
            mimetype="application/json"
        )

    except Exception as e:
        return func.HttpResponse(
            f"Error: {str(e)}",
            status_code=500
        )
