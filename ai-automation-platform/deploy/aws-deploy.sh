#!/bin/bash

# ARIA AWS Deployment Script
# This script deploys the ARIA platform to AWS using Docker and EC2

set -e

echo "🚀 Starting ARIA AWS Deployment..."

# Configuration
AWS_REGION=${AWS_REGION:-us-east-1}
INSTANCE_TYPE=${INSTANCE_TYPE:-t3.medium}
KEY_NAME=${KEY_NAME:-aria-key}
SECURITY_GROUP=${SECURITY_GROUP:-aria-sg}
AMI_ID=${AMI_ID:-ami-0c02fb55956c7d316}  # Amazon Linux 2

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if AWS CLI is installed
if ! command -v aws &> /dev/null; then
    print_error "AWS CLI is not installed. Please install it first."
    exit 1
fi

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    print_error "Docker is not installed. Please install it first."
    exit 1
fi

# Create security group
print_status "Creating security group..."
aws ec2 create-security-group \
    --group-name $SECURITY_GROUP \
    --description "Security group for ARIA platform" \
    --region $AWS_REGION || print_warning "Security group may already exist"

# Add security group rules
print_status "Configuring security group rules..."
aws ec2 authorize-security-group-ingress \
    --group-name $SECURITY_GROUP \
    --protocol tcp \
    --port 22 \
    --cidr 0.0.0.0/0 \
    --region $AWS_REGION || print_warning "SSH rule may already exist"

aws ec2 authorize-security-group-ingress \
    --group-name $SECURITY_GROUP \
    --protocol tcp \
    --port 80 \
    --cidr 0.0.0.0/0 \
    --region $AWS_REGION || print_warning "HTTP rule may already exist"

aws ec2 authorize-security-group-ingress \
    --group-name $SECURITY_GROUP \
    --protocol tcp \
    --port 443 \
    --cidr 0.0.0.0/0 \
    --region $AWS_REGION || print_warning "HTTPS rule may already exist"

aws ec2 authorize-security-group-ingress \
    --group-name $SECURITY_GROUP \
    --protocol tcp \
    --port 5000 \
    --cidr 0.0.0.0/0 \
    --region $AWS_REGION || print_warning "API rule may already exist"

# Create key pair if it doesn't exist
print_status "Creating key pair..."
if ! aws ec2 describe-key-pairs --key-names $KEY_NAME --region $AWS_REGION &> /dev/null; then
    aws ec2 create-key-pair \
        --key-name $KEY_NAME \
        --query 'KeyMaterial' \
        --output text \
        --region $AWS_REGION > ${KEY_NAME}.pem
    chmod 400 ${KEY_NAME}.pem
    print_status "Key pair created: ${KEY_NAME}.pem"
else
    print_warning "Key pair $KEY_NAME already exists"
fi

# Launch EC2 instance
print_status "Launching EC2 instance..."
INSTANCE_ID=$(aws ec2 run-instances \
    --image-id $AMI_ID \
    --count 1 \
    --instance-type $INSTANCE_TYPE \
    --key-name $KEY_NAME \
    --security-groups $SECURITY_GROUP \
    --region $AWS_REGION \
    --user-data file://user-data.sh \
    --query 'Instances[0].InstanceId' \
    --output text)

print_status "Instance launched: $INSTANCE_ID"

# Wait for instance to be running
print_status "Waiting for instance to be running..."
aws ec2 wait instance-running --instance-ids $INSTANCE_ID --region $AWS_REGION

# Get public IP
PUBLIC_IP=$(aws ec2 describe-instances \
    --instance-ids $INSTANCE_ID \
    --query 'Reservations[0].Instances[0].PublicIpAddress' \
    --output text \
    --region $AWS_REGION)

print_status "Instance is running at: $PUBLIC_IP"

# Wait for SSH to be available
print_status "Waiting for SSH to be available..."
while ! nc -z $PUBLIC_IP 22; do
    sleep 5
done

# Deploy application
print_status "Deploying ARIA application..."
scp -i ${KEY_NAME}.pem -o StrictHostKeyChecking=no -r ../backend ec2-user@$PUBLIC_IP:~/
scp -i ${KEY_NAME}.pem -o StrictHostKeyChecking=no docker-compose.yml ec2-user@$PUBLIC_IP:~/
scp -i ${KEY_NAME}.pem -o StrictHostKeyChecking=no .env ec2-user@$PUBLIC_IP:~/

# Install and start services
ssh -i ${KEY_NAME}.pem -o StrictHostKeyChecking=no ec2-user@$PUBLIC_IP << 'EOF'
    # Update system
    sudo yum update -y
    
    # Install Docker
    sudo yum install -y docker
    sudo systemctl start docker
    sudo systemctl enable docker
    sudo usermod -a -G docker ec2-user
    
    # Install Docker Compose
    sudo curl -L "https://github.com/docker/compose/releases/download/v2.20.0/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
    sudo chmod +x /usr/local/bin/docker-compose
    
    # Start ARIA services
    cd ~
    docker-compose up -d
EOF

print_status "✅ ARIA deployment completed successfully!"
print_status "🌐 Access ARIA at: http://$PUBLIC_IP"
print_status "🔧 SSH access: ssh -i ${KEY_NAME}.pem ec2-user@$PUBLIC_IP"

echo ""
echo "📋 Deployment Summary:"
echo "  Instance ID: $INSTANCE_ID"
echo "  Public IP: $PUBLIC_IP"
echo "  Region: $AWS_REGION"
echo "  Security Group: $SECURITY_GROUP"
echo "  Key Pair: $KEY_NAME"
echo ""
echo "🎉 ARIA is now live and ready to revolutionize your business automation!"

