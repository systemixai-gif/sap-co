#!/bin/bash

# ARIA EC2 User Data Script
# Automatically sets up ARIA on a fresh EC2 instance

set -e

# Update system
yum update -y

# Install Docker
yum install -y docker
systemctl start docker
systemctl enable docker
usermod -a -G docker ec2-user

# Install Docker Compose
curl -L "https://github.com/docker/compose/releases/download/v2.20.0/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
chmod +x /usr/local/bin/docker-compose

# Install additional tools
yum install -y git curl wget htop

# Create application directory
mkdir -p /opt/aria
cd /opt/aria

# Clone ARIA repository (replace with your actual repo)
git clone https://github.com/your-org/aria-platform.git .

# Set up environment
cp deploy/.env.example deploy/.env

# Generate secure secrets
SECRET_KEY=$(openssl rand -hex 32)
JWT_SECRET=$(openssl rand -hex 32)
ENCRYPTION_KEY=$(openssl rand -hex 16)

# Update environment file with generated secrets
sed -i "s/your-super-secret-key-change-this-in-production/$SECRET_KEY/" deploy/.env
sed -i "s/your-jwt-secret-key/$JWT_SECRET/" deploy/.env
sed -i "s/your-32-character-encryption-key/$ENCRYPTION_KEY/" deploy/.env

# Create SSL certificates (self-signed for development)
mkdir -p deploy/ssl
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
    -keyout deploy/ssl/key.pem \
    -out deploy/ssl/cert.pem \
    -subj "/C=US/ST=State/L=City/O=Organization/CN=aria-app.com"

# Set proper permissions
chown -R ec2-user:ec2-user /opt/aria
chmod 600 deploy/ssl/key.pem

# Start ARIA services
cd deploy
docker-compose up -d

# Create systemd service for auto-start
cat > /etc/systemd/system/aria.service << EOF
[Unit]
Description=ARIA Business Automation Platform
Requires=docker.service
After=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/opt/aria/deploy
ExecStart=/usr/local/bin/docker-compose up -d
ExecStop=/usr/local/bin/docker-compose down
TimeoutStartSec=0
User=ec2-user

[Install]
WantedBy=multi-user.target
EOF

# Enable auto-start
systemctl enable aria.service

# Install monitoring tools
yum install -y cloudwatch-agent

# Create log rotation
cat > /etc/logrotate.d/aria << EOF
/opt/aria/backend/logs/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 644 ec2-user ec2-user
}
EOF

# Set up firewall (if needed)
# systemctl start firewalld
# firewall-cmd --permanent --add-port=80/tcp
# firewall-cmd --permanent --add-port=443/tcp
# firewall-cmd --permanent --add-port=5000/tcp
# firewall-cmd --reload

# Create status check script
cat > /opt/aria/check-status.sh << 'EOF'
#!/bin/bash
echo "=== ARIA Status Check ==="
echo "Date: $(date)"
echo ""

echo "Docker Services:"
docker-compose -f /opt/aria/deploy/docker-compose.yml ps

echo ""
echo "Health Check:"
curl -s http://localhost:5000/health | python3 -m json.tool || echo "Health check failed"

echo ""
echo "System Resources:"
free -h
df -h /

echo ""
echo "Recent Logs:"
tail -n 10 /opt/aria/backend/logs/aria.log 2>/dev/null || echo "No logs found"
EOF

chmod +x /opt/aria/check-status.sh

# Create backup script
cat > /opt/aria/backup.sh << 'EOF'
#!/bin/bash
BACKUP_DIR="/opt/aria/backups"
DATE=$(date +%Y%m%d_%H%M%S)

mkdir -p $BACKUP_DIR

# Backup database
docker exec aria_db pg_dump -U aria_user aria_db > $BACKUP_DIR/db_backup_$DATE.sql

# Backup configuration
tar -czf $BACKUP_DIR/config_backup_$DATE.tar.gz deploy/.env deploy/ssl/

# Cleanup old backups (keep last 7 days)
find $BACKUP_DIR -name "*.sql" -mtime +7 -delete
find $BACKUP_DIR -name "*.tar.gz" -mtime +7 -delete

echo "Backup completed: $DATE"
EOF

chmod +x /opt/aria/backup.sh

# Set up daily backup cron job
echo "0 2 * * * /opt/aria/backup.sh >> /var/log/aria-backup.log 2>&1" | crontab -u ec2-user -

# Final status
echo "ARIA installation completed successfully!"
echo "Access ARIA at: http://$(curl -s http://169.254.169.254/latest/meta-data/public-ipv4)"
echo "Status check: /opt/aria/check-status.sh"

