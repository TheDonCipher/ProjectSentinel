#!/bin/bash
# Backup Script for Project Sentinel
# Creates backups of database and configuration files

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Configuration
BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
RETENTION_DAYS="${RETENTION_DAYS:-30}"

echo -e "${BLUE}🔄 Project Sentinel Backup Script${NC}"
echo "=================================="
echo "Backup Directory: $BACKUP_DIR"
echo "Timestamp: $TIMESTAMP"
echo ""

# Create backup directory
mkdir -p "$BACKUP_DIR"

# Function to backup PostgreSQL database
backup_database() {
    echo -e "${BLUE}Backing up PostgreSQL database...${NC}"
    
    # Get database connection info
    if [ -f ".env" ]; then
        source .env
    fi
    
    DB_HOST="${POSTGRES_HOST:-localhost}"
    DB_PORT="${POSTGRES_PORT:-5432}"
    DB_NAME="${POSTGRES_DB:-sentinel_db}"
    DB_USER="${POSTGRES_USER:-sentinel_user}"
    
    backup_file="$BACKUP_DIR/postgres_backup_$TIMESTAMP.sql"
    
    # Create database backup
    if command -v docker &> /dev/null && docker ps | grep -q "sentinel_postgres"; then
        # Backup from Docker container
        docker exec sentinel_postgres_prod pg_dump -U "$DB_USER" "$DB_NAME" > "$backup_file"
    else
        # Direct backup
        PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" "$DB_NAME" > "$backup_file"
    fi
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ Database backup created: $backup_file${NC}"
        
        # Compress backup
        gzip "$backup_file"
        echo -e "${GREEN}✓ Database backup compressed: $backup_file.gz${NC}"
    else
        echo -e "${RED}✗ Database backup failed${NC}"
        return 1
    fi
}

# Function to backup Redis data
backup_redis() {
    echo -e "${BLUE}Backing up Redis data...${NC}"
    
    backup_file="$BACKUP_DIR/redis_backup_$TIMESTAMP.rdb"
    
    if command -v docker &> /dev/null && docker ps | grep -q "sentinel_redis"; then
        # Backup from Docker container
        docker exec sentinel_redis_prod redis-cli BGSAVE
        sleep 5
        docker cp sentinel_redis_prod:/data/dump.rdb "$backup_file"
    else
        # Direct backup (copy RDB file)
        redis_data_dir="${REDIS_DATA_DIR:-/var/lib/redis}"
        if [ -f "$redis_data_dir/dump.rdb" ]; then
            cp "$redis_data_dir/dump.rdb" "$backup_file"
        else
            echo -e "${YELLOW}⚠ Redis dump file not found, skipping Redis backup${NC}"
            return 0
        fi
    fi
    
    if [ -f "$backup_file" ]; then
        echo -e "${GREEN}✓ Redis backup created: $backup_file${NC}"
        gzip "$backup_file"
        echo -e "${GREEN}✓ Redis backup compressed: $backup_file.gz${NC}"
    else
        echo -e "${RED}✗ Redis backup failed${NC}"
        return 1
    fi
}

# Function to backup configuration files
backup_configs() {
    echo -e "${BLUE}Backing up configuration files...${NC}"
    
    config_backup="$BACKUP_DIR/configs_backup_$TIMESTAMP.tar.gz"
    
    # List of configuration files to backup
    config_files=(
        ".env"
        ".env.production"
        "docker-compose.yml"
        "docker-compose.prod.yml"
        "nginx/nginx.conf"
        "monitoring/prometheus/prometheus.yml"
        "monitoring/prometheus/alert_rules.yml"
        "k8s/"
    )
    
    # Create tar archive of configuration files
    existing_files=()
    for file in "${config_files[@]}"; do
        if [ -e "$file" ]; then
            existing_files+=("$file")
        fi
    done
    
    if [ ${#existing_files[@]} -gt 0 ]; then
        tar -czf "$config_backup" "${existing_files[@]}"
        echo -e "${GREEN}✓ Configuration backup created: $config_backup${NC}"
    else
        echo -e "${YELLOW}⚠ No configuration files found to backup${NC}"
    fi
}

# Function to backup logs
backup_logs() {
    echo -e "${BLUE}Backing up application logs...${NC}"
    
    logs_backup="$BACKUP_DIR/logs_backup_$TIMESTAMP.tar.gz"
    
    # Log directories to backup
    log_dirs=(
        "backend/logs"
        "services/data_acquisition/logs"
        "services/analysis_engine/logs"
    )
    
    existing_log_dirs=()
    for dir in "${log_dirs[@]}"; do
        if [ -d "$dir" ]; then
            existing_log_dirs+=("$dir")
        fi
    done
    
    # Also backup Docker volume logs if available
    if command -v docker &> /dev/null; then
        temp_log_dir="/tmp/sentinel_logs_$TIMESTAMP"
        mkdir -p "$temp_log_dir"
        
        # Copy logs from Docker volumes
        volumes=("backend_logs" "data_acquisition_logs" "analysis_logs")
        for volume in "${volumes[@]}"; do
            if docker volume inspect "$volume" &> /dev/null; then
                docker run --rm -v "$volume":/source -v "$temp_log_dir":/dest alpine cp -r /source "/dest/$volume"
            fi
        done
        
        if [ "$(ls -A $temp_log_dir)" ]; then
            existing_log_dirs+=("$temp_log_dir")
        fi
    fi
    
    if [ ${#existing_log_dirs[@]} -gt 0 ]; then
        tar -czf "$logs_backup" "${existing_log_dirs[@]}"
        echo -e "${GREEN}✓ Logs backup created: $logs_backup${NC}"
        
        # Cleanup temp directory
        if [ -d "/tmp/sentinel_logs_$TIMESTAMP" ]; then
            rm -rf "/tmp/sentinel_logs_$TIMESTAMP"
        fi
    else
        echo -e "${YELLOW}⚠ No log directories found to backup${NC}"
    fi
}

# Function to upload backup to cloud storage (optional)
upload_to_cloud() {
    echo -e "${BLUE}Uploading backups to cloud storage...${NC}"
    
    if [ -n "$AWS_S3_BUCKET" ]; then
        echo -e "${YELLOW}Uploading to S3 bucket: $AWS_S3_BUCKET${NC}"
        
        for backup_file in "$BACKUP_DIR"/*_"$TIMESTAMP"*; do
            if [ -f "$backup_file" ]; then
                aws s3 cp "$backup_file" "s3://$AWS_S3_BUCKET/sentinel-backups/$(basename "$backup_file")"
                if [ $? -eq 0 ]; then
                    echo -e "${GREEN}✓ Uploaded: $(basename "$backup_file")${NC}"
                else
                    echo -e "${RED}✗ Failed to upload: $(basename "$backup_file")${NC}"
                fi
            fi
        done
    else
        echo -e "${YELLOW}⚠ No cloud storage configured, skipping upload${NC}"
    fi
}

# Function to cleanup old backups
cleanup_old_backups() {
    echo -e "${BLUE}Cleaning up old backups (older than $RETENTION_DAYS days)...${NC}"
    
    if [ -d "$BACKUP_DIR" ]; then
        # Find and remove old backup files
        old_files=$(find "$BACKUP_DIR" -name "*_backup_*" -type f -mtime +$RETENTION_DAYS)
        
        if [ -n "$old_files" ]; then
            echo "$old_files" | while read -r file; do
                rm "$file"
                echo -e "${GREEN}✓ Removed old backup: $(basename "$file")${NC}"
            done
        else
            echo -e "${GREEN}✓ No old backups to remove${NC}"
        fi
    fi
}

# Function to verify backups
verify_backups() {
    echo -e "${BLUE}Verifying backup integrity...${NC}"
    
    for backup_file in "$BACKUP_DIR"/*_"$TIMESTAMP"*; do
        if [ -f "$backup_file" ]; then
            case "$backup_file" in
                *.gz)
                    if gzip -t "$backup_file" 2>/dev/null; then
                        echo -e "${GREEN}✓ $(basename "$backup_file") is valid${NC}"
                    else
                        echo -e "${RED}✗ $(basename "$backup_file") is corrupted${NC}"
                    fi
                    ;;
                *.tar.gz)
                    if tar -tzf "$backup_file" &>/dev/null; then
                        echo -e "${GREEN}✓ $(basename "$backup_file") is valid${NC}"
                    else
                        echo -e "${RED}✗ $(basename "$backup_file") is corrupted${NC}"
                    fi
                    ;;
                *)
                    echo -e "${GREEN}✓ $(basename "$backup_file") created${NC}"
                    ;;
            esac
        fi
    done
}

# Main backup function
main() {
    echo -e "${BLUE}Starting backup process...${NC}"
    
    # Create backups
    backup_database
    backup_redis
    backup_configs
    backup_logs
    
    # Verify backups
    verify_backups
    
    # Upload to cloud (if configured)
    upload_to_cloud
    
    # Cleanup old backups
    cleanup_old_backups
    
    echo -e "\n${GREEN}🎉 Backup completed successfully!${NC}"
    echo "=================================="
    echo "Backup location: $BACKUP_DIR"
    echo "Files created:"
    ls -la "$BACKUP_DIR"/*_"$TIMESTAMP"* 2>/dev/null || echo "No backup files found"
}

# Function to show usage
usage() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  -d, --dir DIR         Backup directory (default: ./backups)"
    echo "  -r, --retention DAYS  Retention period in days (default: 30)"
    echo "  -h, --help           Show this help message"
    echo ""
    echo "Environment variables:"
    echo "  AWS_S3_BUCKET        S3 bucket for cloud backup"
    echo "  RETENTION_DAYS       Backup retention period"
    echo ""
    echo "Examples:"
    echo "  $0                           # Create backup with default settings"
    echo "  $0 -d /var/backups -r 7      # Custom directory and 7-day retention"
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -d|--dir)
            BACKUP_DIR="$2"
            shift 2
            ;;
        -r|--retention)
            RETENTION_DAYS="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo -e "${RED}Unknown option: $1${NC}"
            usage
            exit 1
            ;;
    esac
done

# Run main function
main "$@"