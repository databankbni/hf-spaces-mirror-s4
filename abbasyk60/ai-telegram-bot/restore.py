import os, json, shutil, tarfile
from pathlib import Path

WS_DIR = Path("/app/data")
BACKUP_DIR = Path("/app/backup")

def restore_backup(backup_path):
    backup_path = Path(backup_path)
    
    if not backup_path.exists():
        print(f"Backup not found: {backup_path}")
        return False
    
    files_to_restore = [
        "connections.json",
        "alerts.json",
        "installed_plugins.json",
        ".model",
    ]
    
    dirs_to_restore = [
        "memory",
        "workspace",
        "user_memory",
        "user_tasks",
        "user_skills",
        "plugins",
        "workspace_files",
    ]
    
    for f in files_to_restore:
        src = backup_path / f
        if src.exists():
            shutil.copy2(src, WS_DIR / f)
            print(f"Restored: {f}")
    
    for d in dirs_to_restore:
        src = backup_path / d
        if src.exists():
            dst = WS_DIR / d
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst)
            print(f"Restored: {d}/")
    
    print("Restore complete!")
    return True

def extract_and_restore(archive_path):
    archive_path = Path(archive_path)
    
    if not archive_path.exists():
        print(f"Archive not found: {archive_path}")
        return False
    
    extract_dir = BACKUP_DIR / "temp_restore"
    if extract_dir.exists():
        shutil.rmtree(extract_dir)
    
    with tarfile.open(archive_path, "r:gz") as tar:
        tar.extractall(extract_dir)
    
    backup_dirs = list(extract_dir.iterdir())
    if backup_dirs:
        restore_backup(backup_dirs[0])
    
    shutil.rmtree(extract_dir)
    return True

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        extract_and_restore(sys.argv[1])
    else:
        print("Usage: python restore.py <backup.tar.gz>")
        print("   or: python restore.py <backup_directory>")
