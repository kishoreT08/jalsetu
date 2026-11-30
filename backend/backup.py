#!/usr/bin/env python3
"""
JalSetu (जलसेतु) - CLI Backup & Restore Utility
Karasangal Gram Panchayat (LGD: 224150)

Usage:
    python backend/backup.py --backup [--note "Pre-update snapshot"]
    python backend/backup.py --list
    python backend/backup.py --restore <backup_filename.zip>
"""

import sys
import os
import argparse

# Add backend directory to sys.path
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.core.database import SessionLocal
from app.services.backup_service import (
    create_backup, list_backups, restore_backup, get_backup_directory
)


def main():
    parser = argparse.ArgumentParser(
        description="JalSetu Disaster Recovery and Database Backup CLI"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--backup", action="store_true", help="Create a complete database backup")
    group.add_argument("--list", action="store_true", help="List all available backups")
    group.add_argument("--restore", type=str, metavar="FILENAME", help="Restore database from a backup archive")

    parser.add_argument("--note", type=str, default="", help="Optional description/note for the backup")
    parser.add_argument("--dir", type=str, default=None, help="Custom directory for backup archives")

    args = parser.parse_args()
    db = SessionLocal()

    try:
        if args.backup:
            print("🚀 Initiating JalSetu complete database backup...")
            res = create_backup(db=db, note=args.note, backup_dir=args.dir)
            print("✅ Backup created successfully!")
            print(f"   Filename:   {res['backup_name']}")
            print(f"   Size:       {res['file_size_kb']} KB")
            print(f"   SHA256:     {res['sha256_checksum']}")
            print(f"   Tables:     {res['total_tables']}")
            print(f"   Records:    {res['total_records']}")
            print(f"   Directory:  {args.dir or get_backup_directory()}")

        elif args.list:
            backups = list_backups(backup_dir=args.dir)
            print(f"\n📦 Available Backups in {args.dir or get_backup_directory()} ({len(backups)} found):\n")
            if not backups:
                print("   (No backup archives found)")
            else:
                print(f"   {'Filename':<36} | {'Created At':<22} | {'Size (KB)':<10} | {'Records':<8}")
                print("   " + "-" * 85)
                for b in backups:
                    print(f"   {b['filename']:<36} | {b['created_at'][:19]:<22} | {b['file_size_kb']:<10} | {b['total_records']:<8}")
            print()

        elif args.restore:
            print(f"⚠️  Initiating restore from {args.restore}...")
            confirm = input("Are you sure you want to restore? This will replace existing database records. (y/N): ")
            if confirm.lower() != "y":
                print("❌ Restore operation cancelled by user.")
                sys.exit(0)

            res = restore_backup(backup_filename=args.restore, db=db, backup_dir=args.dir)
            print(f"✅ {res['message']}")
            print(f"   Total records restored: {res['total_restored']}")
            for tbl, cnt in res['restored_records_by_table'].items():
                if cnt > 0:
                    print(f"   - {tbl}: {cnt}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
