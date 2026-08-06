# Build image
docker build -t quantarion:latest -f DOCKER/Dockerfile.production .

# Run with GPU (if available)
docker run --gpus all -p 7860:7860 quantarion:latest

# Kubernetes (scale to many users)
kubectl apply -f DOCKER/kubernetes/deployment.yaml