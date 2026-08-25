import sys

from loguru import logger

# 移除默认 handler，自定义输出
logger.remove()

# 控制台输出：彩色，DEBUG 级别
logger.add(
    sys.stderr,
    format=(
        "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
        "<level>{level:<8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
        "<level>{message}</level>"
    ),
    level="DEBUG",
)

# 文件输出：按天轮转，INFO 级别
logger.add(
    "logs/{time:YYYY-MM-DD}.log",
    rotation="10 MB",
    retention="7 days",
    compression="zip",
    format=(
        "{time:YYYY-MM-DD HH:mm:ss} | "
        "{level:<8} | "
        "{name}:{function}:{line} - {message}"
    ),
    level="INFO",
)
