# DevOps Project Wiki: Flask App on AWS (Docker + ECR + EC2)

## 1. Overview

I built a small Python web app, containerised it with Docker, stored the image in AWS ECR, deployed it by hand on an EC2 Linux server, and verified it was live on the public internet. I then tore everything down to avoid charges.

**Skills practised:** AWS (IAM, ECR, EC2, security groups), Linux (SSH, systemd, Docker CLI), Python (Flask, gunicorn), networking (ports, firewalls, public IPs, HTTP vs HTTPS), Docker (images, containers, registries), Git/GitHub.

**Next steps (planned):** Terraform to create the infrastructure as code, and a CI/CD pipeline (GitHub Actions) to automate build, push and deploy.

## 2. Architecture

```
Developer PC (Docker)
    |  docker build + docker push
    v
AWS ECR  (private image registry, af-south-1)
    |  docker pull (authorised by an IAM role)
    v
EC2 instance (Amazon Linux 2023, t3.micro)
    |  Docker container: gunicorn serving Flask on port 8000
    |  host port 80 -> container port 8000
    v
Security group (firewall): 22 from my IP only, 80 from anywhere
    |
    v
Internet user -> http://<public-ip>/
```

## 3. The application

| Route | Purpose |
|---|---|
| `/` | HTML page showing app version and the container hostname |
| `/health` | JSON health check (`{"status": "ok"}`) used to verify the deployment |
| `/info` | JSON with version and hostname |

The Dockerfile uses `python:3.12-slim`, installs dependencies first (so Docker caches that layer), and runs as a non-root user.

## 4. Steps I followed

1. **Installed tools:** AWS CLI v2 (plus Git, Docker, VS Code).
2. **AWS account setup:** created an IAM user for CLI use instead of using the root account, created a billing budget alert, and ran `aws configure`.
3. **Built and tested locally:** `docker build`, `docker run -p 8000:8000`, checked `localhost:8000`.
4. **Created the ECR repository and pushed the image:**
   ```bash
   aws ecr create-repository --repository-name devops-app --region af-south-1
   aws ecr get-login-password --region af-south-1 | docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.af-south-1.amazonaws.com
   docker build --platform linux/amd64 -t devops-app .
   docker tag devops-app:latest <ACCOUNT_ID>.dkr.ecr.af-south-1.amazonaws.com/devops-app:latest
   docker push <ACCOUNT_ID>.dkr.ecr.af-south-1.amazonaws.com/devops-app:latest
   ```
5. **Created an IAM role** (`AmazonEC2ContainerRegistryReadOnly`) so the server can pull images without stored credentials.
6. **Launched EC2:** Amazon Linux 2023, t3.micro, key pair, security group (SSH from my IP, HTTP from anywhere), IAM role attached.
7. **Deployed by hand over SSH:**
   ```bash
   sudo dnf install -y docker
   sudo systemctl enable --now docker
   aws ecr get-login-password --region af-south-1 | sudo docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.af-south-1.amazonaws.com
   sudo docker run -d -p 80:8000 --restart always --name devops-app <ACCOUNT_ID>.dkr.ecr.af-south-1.amazonaws.com/devops-app:latest
   ```
8. **Verified it was live:** `curl localhost/health` on the server, then `curl.exe http://<public-ip>/health` from my PC, then the browser.
9. **Cleaned up** all AWS resources (see section 7).

## 5. Problems I hit and how I solved them

### 5.1 `docker push` timed out
- **Symptom:** `net/http: timeout awaiting response headers` partway through the push.
- **Cause:** unstable connection to the AWS region while uploading several layers in parallel.
- **Fix:** retried (already-pushed layers are skipped), re-authenticated to ECR, and limited Docker to one concurrent upload (`"max-concurrent-uploads": 1`).
- **Lesson:** Docker pushes are resumable layer by layer, so retrying is safe.

### 5.2 Region consistency
- I pushed to `af-south-1` (Cape Town), so the EC2 instance and every CLI command also had to use `af-south-1`. Resources in the wrong region simply look "missing".
- **Lesson:** always check the region selector in the console and the `--region` flag.

### 5.3 Browser showed "Internal Server Error", but the app was healthy
- **Evidence gathered:** `docker logs` showed `WORKER TIMEOUT (no URI read)`, while `curl` to `/`, `/health` and `/info` all returned `200 OK` on the server.
- **Cause 1:** browsers open idle "speculative" connections. Gunicorn's default sync worker handles one connection at a time, so an idle connection blocks it.
- **Fix 1:** switched to threaded workers: `gunicorn --workers 2 --threads 4 --worker-class gthread --timeout 60`.
- **Cause 2:** the main browser was auto-upgrading `http://` to `https://`, but the server has no TLS certificate. The app worked in another browser.
- **Lesson:** isolate the layers. Test from the server (`curl localhost`), then from my PC (`curl.exe`), then the browser. Each test removes one suspect. In production you would put a load balancer or reverse proxy with HTTPS in front.

## 6. Security notes

- Used an IAM user, not the root account, for the CLI.
- SSH (port 22) was restricted to my IP only.
- The EC2 server used an IAM role instead of stored access keys.
- The container runs as a non-root user.
- `.gitignore` excludes `.pem` keys, `.env` files and Terraform state. Credentials and key files are never committed.
- Known shortcut for this learning project: the IAM user had broad permissions. Real projects should use least privilege.

## 7. Cleanup (to avoid charges)

Resources were deleted in this order, in region af-south-1:

1. Terminated the EC2 instance.
2. Deleted the ECR repository (and its images).
3. Deleted the key pair and the security group.
4. Deleted the IAM role, and deactivated or deleted the CLI access key.
5. Checked the Billing dashboard and Cost Explorer for anything still running.

## 8. What I learned

- How the pieces fit: image registry -> server -> container -> firewall -> internet.
- A systematic debugging approach: logs first, then test each network layer separately.
- Why automation matters. Every step above was manual, and each is a candidate for Terraform (infrastructure) or CI/CD (build, push, deploy).

## 9. Roadmap

- [ ] Terraform: provision ECR, the IAM role, the security group and EC2 in code.
- [ ] GitHub Actions: build, push and deploy on every commit.
- [ ] HTTPS with a load balancer and certificate.
- [ ] Monitoring and logging with CloudWatch.