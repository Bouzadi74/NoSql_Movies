#!/bin/bash
# View logs for CineVault services

SERVICE="${1:-backend}"

case $SERVICE in
    backend)
        docker-compose logs -f backend
        ;;
    frontend)
        docker-compose logs -f frontend
        ;;
    hbase)
        docker-compose logs -f hbase
        ;;
    zookeeper)
        docker-compose logs -f zookeeper
        ;;
    all)
        docker-compose logs -f
        ;;
    *)
        echo "Usage: $0 [backend|frontend|hbase|zookeeper|all]"
        exit 1
        ;;
esac
