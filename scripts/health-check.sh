#!/bin/bash

set -e

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

NAMESPACE="vectrabank"
TIMEOUT=300  # 5 minutes
INTERVAL=10  # 10 seconds

while [[ $# -gt 0 ]]; do
  case $1 in
    -n|--namespace)
      NAMESPACE="$2"
      shift 2
      ;;
    -t|--timeout)
      TIMEOUT="$2"
      shift 2
      ;;
    *)
      echo "Unknown option: $1"
      exit 1
      ;;
  esac
done

echo -e "${GREEN}Running health checks for VectraBank Agentic RAG...${NC}"

# Function to check pod status
check_pods() {
  echo -e "${YELLOW}Checking pod status...${NC}"
  
  local unhealthy_pods=$(kubectl get pods -n "$NAMESPACE" -l app=vectrabank-agentic \
    --field-selector=status.phase!=Running,status.phase!=Succeeded \
    -o name)
  
  if [ -n "$unhealthy_pods" ]; then
    echo -e "${RED}Unhealthy pods found:${NC}"
    echo "$unhealthy_pods"
    return 1
  fi
  
  local not_ready_pods=$(kubectl get pods -n "$NAMESPACE" -l app=vectrabank-agentic \
    -o jsonpath='{range .items[?(@.status.conditions[?(@.type=="Ready")].status!="True")]}{.metadata.name}{"\n"}{end}')
  
  if [ -n "$not_ready_pods" ]; then
    echo -e "${RED}Pods not ready:${NC}"
    echo "$not_ready_pods"
    return 1
  fi
  
  echo -e "${GREEN}✓ All pods are healthy and ready${NC}"
  return 0
}

# Function to check service endpoints
check_services() {
  echo -e "${YELLOW}Checking service endpoints...${NC}"
  
  local services=("api-gateway" "coordinator-agent" "agent-pool" "rag-service")
  
  for service in "${services[@]}"; do
    local service_name="vectrabank-$service"
    if kubectl get service "$service_name" -n "$NAMESPACE" &> /dev/null; then
      local endpoint=$(kubectl get endpoints "$service_name" -n "$NAMESPACE" \
        -o jsonpath='{.subsets[*].addresses[*].ip}' | wc -w)
      
      if [ "$endpoint" -eq 0 ]; then
        echo -e "${RED}Service $service_name has no endpoints${NC}"
        return 1
      else
        echo -e "${GREEN}✓ Service $service_name has $endpoint endpoint(s)${NC}"
      fi
    fi
  done
  
  return 0
}

# Function to check API health
check_api_health() {
  echo -e "${YELLOW}Checking API health endpoints...${NC}"
  
  # Get API Gateway service IP
  local api_service=$(kubectl get service vectrabank-api-gateway -n "$NAMESPACE" \
    -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
  
  if [ -z "$api_service" ]; then
    api_service=$(kubectl get service vectrabank-api-gateway -n "$NAMESPACE" \
      -o jsonpath='{.spec.clusterIP}')
  fi
  
  if [ -n "$api_service" ]; then
    local health_endpoints=("/health" "/ready" "/metrics")
    
    for endpoint in "${health_endpoints[@]}"; do
      if curl -s -f "http://$api_service:80$endpoint" > /dev/null; then
        echo -e "${GREEN}✓ API endpoint $endpoint is accessible${NC}"
      else
        echo -e "${RED}✗ API endpoint $endpoint is not accessible${NC}"
        return 1
      fi
    done
  else
    echo -e "${YELLOW}⚠ API Gateway service not found${NC}"
  fi
  
  return 0
}

# Function to check database connectivity
check_databases() {
  echo -e "${YELLOW}Checking database connectivity...${NC}"
  
  # Check Redis
  local redis_pod=$(kubectl get pods -n "$NAMESPACE" -l app=redis -o jsonpath='{.items[0].metadata.name}')
  if [ -n "$redis_pod" ]; then
    if kubectl exec -n "$NAMESPACE" "$redis_pod" -- redis-cli ping | grep -q "PONG"; then
      echo -e "${GREEN}✓ Redis is responsive${NC}"
    else
      echo -e "${RED}✗ Redis is not responsive${NC}"
      return 1
    fi
  fi
  
  # Check PostgreSQL
  local postgres_pod=$(kubectl get pods -n "$NAMESPACE" -l app=postgresql -o jsonpath='{.items[0].metadata.name}')
  if [ -n "$postgres_pod" ]; then
    if kubectl exec -n "$NAMESPACE" "$postgres_pod" -- pg_isready -U agent_user; then
      echo -e "${GREEN}✓ PostgreSQL is responsive${NC}"
    else
      echo -e "${RED}✗ PostgreSQL is not responsive${NC}"
      return 1
    fi
  fi
  
  return 0
}

# Function to run synthetic transactions
run_synthetic_tests() {
  echo -e "${YELLOW}Running synthetic transactions...${NC}"
  
  local api_service=$(kubectl get service vectrabank-api-gateway -n "$NAMESPACE" \
    -o jsonpath='{.spec.clusterIP}')
  
  if [ -n "$api_service" ]; then
    # Test 1: Simple health check
    echo -e "${YELLOW}Test 1: API Health Check${NC}"
    curl -s "http://$api_service:80/health" | jq -r '.status' | grep -q "healthy" && \
      echo -e "${GREEN}✓ API health check passed${NC}" || \
      echo -e "${RED}✗ API health check failed${NC}"
    
    # Test 2: Simple chat query
    echo -e "${YELLOW}Test 2: Chat Endpoint${NC}"
    response=$(curl -s -X POST "http://$api_service:80/api/v1/chat" \
      -H "Content-Type: application/json" \
      -d '{"message": "What are your banking hours?", "session_id": "test-123"}')
    
    if echo "$response" | jq -e '.response' > /dev/null; then
      echo -e "${GREEN}✓ Chat endpoint working${NC}"
    else
      echo -e "${RED}✗ Chat endpoint failed${NC}"
      echo "Response: $response"
    fi
    
    # Test 3: Agent registry
    echo -e "${YELLOW}Test 3: Agent Registry${NC}"
    if curl -s "http://$api_service:80/api/v1/agents" | jq -e '.agents' > /dev/null; then
      echo -e "${GREEN}✓ Agent registry accessible${NC}"
    else
      echo -e "${RED}✗ Agent registry failed${NC}"
    fi
  fi
  
  return 0
}

# Wait for deployment to be ready
wait_for_deployment() {
  echo -e "${YELLOW}Waiting for deployment to be ready (timeout: ${TIMEOUT}s)...${NC}"
  
  local start_time=$(date +%s)
  local end_time=$((start_time + TIMEOUT))
  
  while [ $(date +%s) -lt $end_time ]; do
    if check_pods && check_services; then
      echo -e "${GREEN}✓ Deployment is ready${NC}"
      return 0
    fi
    
    echo -e "${YELLOW}Waiting for pods to be ready...${NC}"
    sleep $INTERVAL
  done
  
  echo -e "${RED}✗ Deployment timeout exceeded${NC}"
  return 1
}

# Main health check flow
main() {
  echo -e "${GREEN}Starting comprehensive health checks...${NC}"
  
  # Wait for deployment
  wait_for_deployment
  
  # Run checks
  local checks_passed=0
  local total_checks=5
  
  echo -e "${YELLOW}--- Running Health Checks ---${NC}"
  
  check_pods && ((checks_passed++))
  check_services && ((checks_passed++))
  check_api_health && ((checks_passed++))
  check_databases && ((checks_passed++))
  run_synthetic_tests && ((checks_passed++))
  
  echo -e "${YELLOW}--- Health Check Summary ---${NC}"
  echo -e "Passed: ${GREEN}$checks_passed/${total_checks}${NC}"
  
  if [ $checks_passed -eq $total_checks ]; then
    echo -e "${GREEN}🎉 All health checks passed!${NC}"
    return 0
  else
    echo -e "${RED}⚠ Some health checks failed${NC}"
    return 1
  fi
}

# Run main function
main