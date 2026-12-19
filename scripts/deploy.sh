#!/usr/bin/env bash
# Deploy the stack, then publish the web app with the live API and sign-in settings.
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
API=$(out ApiUrl); WEB=$(out WebUrl); BUCKET=$(out WebBucketName); DIST=$(out DistributionId); CLIENT=$(out UserPoolClientId)
cat > web/config.js <<EOF
// Written by scripts/deploy.sh from the stack outputs.
window.NUSKHA_API = "$API";
window.NUSKHA_AUTH = { region: "$AWS_REGION", clientId: "$CLIENT" };
EOF
# browsers re-check each load (a cheap 304); CloudFront keeps a day and is invalidated below
# cp, not sync: sync skips unchanged files, which would keep their old headers. The site is a few hundred KB.
aws s3 cp web/ "s3://$BUCKET/" --recursive --region "$AWS_REGION" --cache-control "max-age=0, s-maxage=86400" --only-show-errors
aws s3 sync web/ "s3://$BUCKET/" --delete --region "$AWS_REGION" --only-show-errors   # removes deleted files
# CloudFront keeps files for up to a day: drop its copies so the new version shows at once.
aws cloudfront create-invalidation --distribution-id "$DIST" --paths "/*" --query "Invalidation.Status" --output text
echo "API: $API"
echo "Web: $WEB"
