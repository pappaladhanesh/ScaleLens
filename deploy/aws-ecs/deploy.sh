# deploy/aws-ecs/deploy.sh
# AWS ECS deployment script for ScaleLens.
#
# Prerequisites:
#   - AWS CLI configured (aws configure)
#   - Docker logged in to ECR (aws ecr get-login-password | docker login ...)
#   - ECS cluster named "scalelens" already exists
#   - ALB target group and listener configured
#
# Usage:
#   chmod +x deploy.sh
#   AWS_ACCOUNT_ID=123456789012 AWS_REGION=us-east-1 ./deploy.sh

set -euo pipefail

: "${AWS_ACCOUNT_ID:?Set AWS_ACCOUNT_ID}"
: "${AWS_REGION:=${AWS_DEFAULT_REGION:-us-east-1}}"

ECR_REGISTRY="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"
CLUSTER="scalelens"
SERVICE="scalelens-backend"
TASK_FAMILY="scalelens"

echo "🔐 Logging in to ECR..."
aws ecr get-login-password --region "$AWS_REGION" \
  | docker login --username AWS --password-stdin "$ECR_REGISTRY"

echo "🔨 Building and pushing images..."
for img in backend nginx; do
  REPO="${ECR_REGISTRY}/scalelens-${img}"
  docker build \
    -f "./${img}/Dockerfile${img == 'backend' && '.prod' || ''}" \
    -t "${REPO}:latest" \
    "./${img}"
  docker push "${REPO}:latest"
done

echo "📋 Registering new task definition..."
# Replace placeholder tokens in task-definition.json with real values.
TASK_DEF=$(sed \
  -e "s/ACCOUNT_ID/${AWS_ACCOUNT_ID}/g" \
  -e "s/REGION/${AWS_REGION}/g" \
  ./deploy/aws-ecs/task-definition.json)

NEW_REVISION=$(aws ecs register-task-definition \
  --cli-input-json "$TASK_DEF" \
  --query "taskDefinition.revision" \
  --output text)

echo "✅ Registered revision: ${TASK_FAMILY}:${NEW_REVISION}"

echo "🚀 Updating ECS service..."
aws ecs update-service \
  --cluster "$CLUSTER" \
  --service "$SERVICE" \
  --task-definition "${TASK_FAMILY}:${NEW_REVISION}" \
  --force-new-deployment \
  --region "$AWS_REGION"

echo "⏳ Waiting for service to stabilise..."
aws ecs wait services-stable \
  --cluster "$CLUSTER" \
  --services "$SERVICE" \
  --region "$AWS_REGION"

echo "🎉 Deployment complete."
