# config.example.py — copy this to config.py and fill in your values.
# Never commit config.py to version control.

# SQL Server (source database)
SQLSERVER_DRIVER   = "ODBC Driver 17 for SQL Server"
SQLSERVER_HOST     = r"YOUR_PC_NAME\SQLEXPRESS"   # e.g. MOCHAN\SQLEXPRESS
SQLSERVER_DATABASE = "your_source_database"        # e.g. otomax

# MySQL (destination database)
MYSQL_HOST     = "your-mysql-host.db.ondigitalocean.com"
MYSQL_PORT     = 25060
MYSQL_USER     = "your_mysql_user"
MYSQL_PASSWORD = "your_mysql_password"
MYSQL_DATABASE = "your_target_database"

# Sync settings
POLL_INTERVAL = 3   # seconds between each poll cycle

# Sender filter — only rows matching these values in the sender column will be synced.
# Adjust to match your provider/operator names.
ALLOWED_SENDERS = ("TELKOMSEL", "XL", "858", "AXIS")
