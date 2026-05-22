#!/usr/bin/env python3
"""测试用例文件 - 包含各种复杂度的函数"""


def simple_function(a, b):
    """简单函数 - 应该是A级"""
    return a + b


def medium_complexity(x, y, z):
    """中等复杂度 - 包含几个条件判断"""
    result = 0
    if x > 0:
        result += y
    elif x < 0:
        result -= z
    else:
        result = y * z

    for i in range(10):
        if i % 2 == 0:
            result += i

    return result


def high_cyclomatic_complexity(a, b, c, d, e):
    """高圈复杂度 - 大量分支"""
    result = 0

    if a > 0:
        result += 1
    if b > 0:
        result += 2
    if c > 0:
        result += 3
    if d > 0:
        result += 4
    if e > 0:
        result += 5

    if a > 10:
        result *= 2
    elif a > 5:
        result *= 3
    elif a > 0:
        result *= 4
    else:
        result *= 5

    if b > 10:
        result += 10
    elif b > 5:
        result += 20
    else:
        result += 30

    for i in range(a):
        if i % 3 == 0:
            result += i
        elif i % 3 == 1:
            result -= i
        else:
            result *= 2

    while result < 100:
        result += 10
        if result > 80:
            break

    try:
        result = result / (a + b + c)
    except ZeroDivisionError:
        result = 0
    except TypeError:
        result = -1

    return result


def deep_nesting(x, y, z, w, v):
    """深度嵌套 - 高认知复杂度"""
    result = 0
    if x > 0:
        if y > 0:
            if z > 0:
                if w > 0:
                    if v > 0:
                        result = x + y + z + w + v
                    else:
                        result = x + y + z + w
                else:
                    if v > 0:
                        result = x + y + z + v
                    else:
                        result = x + y + z
            else:
                if w > 0:
                    if v > 0:
                        result = x + y + w + v
                    else:
                        result = x + y + w
                else:
                    result = x + y
        else:
            result = x
    else:
        result = 0

    if result > 0:
        for i in range(result):
            if i % 2 == 0:
                for j in range(i):
                    if j % 3 == 0:
                        result += j
    return result


def many_parameters(p1, p2, p3, p4, p5, p6, p7, p8):
    """参数过多的函数"""
    total = p1 + p2 + p3 + p4 + p5 + p6 + p7 + p8
    return total


def many_return_points(x, y):
    """多个返回点的函数"""
    if x > 0 and y > 0:
        return x + y
    if x > 0 and y < 0:
        return x - y
    if x < 0 and y > 0:
        return y - x
    if x < 0 and y < 0:
        return -x - y
    if x == 0:
        return y
    if y == 0:
        return x
    return 0


def many_local_variables():
    """大量局部变量的函数"""
    var1 = 1
    var2 = 2
    var3 = 3
    var4 = 4
    var5 = 5
    var6 = 6
    var7 = 7
    var8 = 8
    var9 = 9
    var10 = 10
    result = var1 + var2 + var3 + var4 + var5 + var6 + var7 + var8 + var9 + var10
    return result


def long_function():
    """代码行数很多的函数"""
    result = 0

    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1

    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1

    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1

    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1

    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1

    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1
    result += 1

    return result


def _unused_private_function():
    """未被使用的私有函数"""
    return "This is unused"


def _used_private_function(x):
    """被使用的私有函数"""
    return x * 2


def main_caller():
    """调用其他函数的主函数"""
    result = simple_function(1, 2)
    result += medium_complexity(3, 4, 5)
    result += _used_private_function(10)
    return result


if __name__ == '__main__':
    print(main_caller())
# test comment
# another comment
