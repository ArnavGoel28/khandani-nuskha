#!/usr/bin/env bash
# Deploy the stack, then publish the web app with the live API URL.
# No `sam build`: the Lambda has no dependencies beyond boto3, which the runtime already has.
set -euo pipefail
cd "$(dirname "$0")/.."
STACK=${STACK:-khandani-nuskha}
# SAM may not read `aws login` sessions yet: hand it the same temporary credentials as env vars.
eval "$(aws configure export-credentials --format env)"
export AWS_REGION=${AWS_REGION:-ap-south-1}
sam.cmd deploy --template-file template.yaml --stack-name "$STACK" --region "$AWS_REGION" --resolve-s3 \
  --capabilities CAPABILITY_IAM --no-confirm-changeset --no-fail-on-empty-changeset
out() { aws cloudformation describe-stacks --stack-name "$STACK" --region "$AWS_REGION" --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
API=$(out ApiUrl); WEB=$(out WebUrl); BUCKET=$(out WebBucketName)
echo "window.NUSKHA_API = \"$API\";" > web/config.js
aws s3 sync web/ "s3://$BUCKET/" --delete --region "$AWS_REGION"
echo "API: $API"
echo "Web: $WEB"
