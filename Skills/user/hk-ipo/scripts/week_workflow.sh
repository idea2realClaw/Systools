#!/bin/bash
# 港股打新周次工作流脚本

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 脚本目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(dirname "$SCRIPT_DIR")"

echo -e "${BLUE}🚀 港股打新周次工作流${NC}"
echo -e "${YELLOW}================================${NC}"

# 检查参数
if [ $# -eq 0 ]; then
    echo -e "${RED}用法: $0 <命令> [参数]${NC}"
    echo ""
    echo "命令:"
    echo "  init <周次>     初始化新周"
    echo "  current        显示当前周次"
    echo "  list            列出所有周次"
    echo "  update <周次>   更新到指定周"
    echo "  info <周次>     显示周次详细信息"
    echo ""
    echo "示例:"
    echo "  $0 init 13              # 初始化 Week13"
    echo "  $0 current              # 显示当前周次"
    echo "  $0 list                 # 列出所有周次"
    echo "  $0 update 13            # 更新到 Week13"
    echo "  $0 info 13              # 显示 Week13 信息"
    exit 1
fi

COMMAND=$1
shift

case $COMMAND in
    init)
        if [ $# -eq 0 ]; then
            python3 "$SCRIPT_DIR/init_new_week.py"
        else
            python3 "$SCRIPT_DIR/init_new_week.py" "$1"
        fi
        ;;
    
    current)
        WEEK=$(python3 "$SCRIPT_DIR/get_current_week.py")
        echo -e "${GREEN}✅ 当前周次: Week ${WEEK}${NC}"
        ;;
    
    list)
        python3 "$SCRIPT_DIR/get_current_week.py" --list
        ;;
    
    update)
        if [ $# -eq 0 ]; then
            WEEK=$(python3 "$SCRIPT_DIR/get_current_week.py")
            python3 "$SCRIPT_DIR/update_latest_week.py" "$WEEK"
        else
            python3 "$SCRIPT_DIR/update_latest_week.py" "$1"
        fi
        ;;
    
    info)
        if [ $# -eq 0 ]; then
            python3 "$SCRIPT_DIR/get_current_week.py" --info
        else
            python3 "$SCRIPT_DIR/get_current_week.py" --info
        fi
        ;;
    
    *)
        echo -e "${RED}❌ 未知命令: $COMMAND${NC}"
        echo "运行 '$0' 查看帮助"
        exit 1
        ;;
esac

echo -e "${GREEN}✅ 完成${NC}"
