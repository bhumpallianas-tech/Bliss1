#!/bin/bash
# Create DynamoDB tables for Blissful Abodes. Replace REGION if needed.
set -euo pipefail
REGION="${AWS_REGION:-us-east-1}"

aws dynamodb create-table \
  --region "$REGION" \
  --table-name BlissfulAbodesUsers \
  --attribute-definitions AttributeName=user_id,AttributeType=S AttributeName=email,AttributeType=S \
  --key-schema AttributeName=user_id,KeyType=HASH \
  --global-secondary-indexes '[{"IndexName":"email-index","KeySchema":[{"AttributeName":"email","KeyType":"HASH"}],"Projection":{"ProjectionType":"ALL"}}]' \
  --billing-mode PAY_PER_REQUEST

aws dynamodb create-table \
  --region "$REGION" \
  --table-name BlissfulAbodesRooms \
  --attribute-definitions AttributeName=room_id,AttributeType=S \
  --key-schema AttributeName=room_id,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST

aws dynamodb create-table \
  --region "$REGION" \
  --table-name BlissfulAbodesBookings \
  --attribute-definitions AttributeName=booking_id,AttributeType=S AttributeName=user_id,AttributeType=S \
  --key-schema AttributeName=booking_id,KeyType=HASH \
  --global-secondary-indexes '[{"IndexName":"user_id-index","KeySchema":[{"AttributeName":"user_id","KeyType":"HASH"}],"Projection":{"ProjectionType":"ALL"}}]' \
  --billing-mode PAY_PER_REQUEST

aws dynamodb create-table \
  --region "$REGION" \
  --table-name BlissfulAbodesOccupancy \
  --attribute-definitions AttributeName=room_id,AttributeType=S AttributeName=night,AttributeType=S \
  --key-schema AttributeName=room_id,KeyType=HASH AttributeName=night,KeyType=RANGE \
  --billing-mode PAY_PER_REQUEST

echo "Tables requested in $REGION. Wait until all show ACTIVE before starting the app with STORAGE_BACKEND=dynamodb."
