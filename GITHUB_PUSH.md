# GitHub Push Steps

## 1. Initialize git (if not already)
```powershell
git init
```

## 2. Add files
```powershell
git add .
```

## 3. Commit
```powershell
git commit -m "Initial commit: interview preparation app"
```

## 4. Create your GitHub repo
Create an empty repository on GitHub UI.

## 5. Add remote
Replace `<YOUR_REPO_URL>` with your new repository URL:
```powershell
git remote add origin <YOUR_REPO_URL>
```

## 6. Set branch and push
```powershell
git branch -M main
git push -u origin main
```

## 7. If remote already has commits (README/license)
```powershell
git pull origin main --rebase
git push -u origin main
```
