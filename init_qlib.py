"""初始化 QLib 数据（首次运行需下载，可能较久）"""
import qlib
from qlib.constant import REG_CN
from qlib.tests.data import GetData

if __name__ == "__main__":
    print("下载 QLib 数据...")
    GetData().qlib_data(target_dir="~/.qlib/qlib_data/cn_data", region=REG_CN)
    print("初始化 QLib...")
    qlib.init(provider_uri="~/.qlib/qlib_data/cn_data", region=REG_CN)
    print("QLib 初始化完成。")
