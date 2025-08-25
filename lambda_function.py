import os, json
import boto3
from crawler_emails_cataluna import run_scraper

s3 = boto3.client("s3")
BUCKET = os.getenv("SCRAPER_OUTPUT_BUCKET")  # ej. "mis-resultados-scraper"

def lambda_handler(event, context):
    # Ejecuta tu scraper y recibe un dict: { domain: { email: [sources,…] } }
    results = run_scraper()

    # Serializa en S3
    key = f"results/{context.aws_request_id}.json"
    s3.put_object(
        Bucket=BUCKET,
        Key=key,
        Body=json.dumps(results, ensure_ascii=False).encode("utf-8"),
        ContentType="application/json"
    )
    return {
        "statusCode": 200,
        "body": json.dumps({"s3_key": key})
    }
