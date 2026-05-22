#!/usr/bin/env python3
"""测试ClassDef嵌套的认知复杂度计算"""


class TestClass:
    """测试类 - ClassDef不应该增加认知复杂度的嵌套深度"""

    def method1(self, x):
        """类中的方法1"""
        if x > 0:
            return x * 2
        return x

    def method2(self, x, y):
        """类中的方法2 - 有嵌套"""
        result = 0
        if x > 0:
            if y > 0:
                result = x + y
            else:
                result = x - y
        else:
            result = y
        return result


def standalone_function(x):
    """独立函数"""
    if x > 0:
        for i in range(x):
            if i % 2 == 0:
                x += i
    return x


def _private_unused():
    """未被使用的私有函数"""
    return 42


def _private_used():
    """被使用的私有函数"""
    return 100


def main():
    """主函数"""
    obj = TestClass()
    result = obj.method1(5)
    result += obj.method2(3, 4)
    result += standalone_function(10)
    result += _private_used()
    print(result)
    return result


if __name__ == '__main__':
    main()
