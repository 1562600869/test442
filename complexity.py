#!/usr/bin/env python3
import ast
import os
import sys
import argparse
import json
import subprocess
from collections import defaultdict
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Set, Optional, Tuple


class Colors:
    RESET = '\033[0m'
    BOLD = '\033[1m'
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    GRAY = '\033[90m'

    @classmethod
    def wrap(cls, text: str, color: str) -> str:
        return f"{color}{text}{cls.RESET}"


THRESHOLDS = {
    'cyclomatic_complexity': {'A': 5, 'B': 10, 'C': 20, 'D': float('inf')},
    'cognitive_complexity': {'A': 8, 'B': 15, 'C': 25, 'D': float('inf')},
    'lines_of_code': {'A': 30, 'B': 50, 'C': 100, 'D': float('inf')},
    'parameter_count': {'A': 3, 'B': 5, 'C': 7, 'D': float('inf')},
    'return_points': {'A': 2, 'B': 4, 'C': 6, 'D': float('inf')},
    'local_variables': {'A': 5, 'B': 8, 'C': 12, 'D': float('inf')},
}

WEIGHTS = {
    'cyclomatic_complexity': 0.25,
    'cognitive_complexity': 0.25,
    'lines_of_code': 0.15,
    'parameter_count': 0.15,
    'return_points': 0.10,
    'local_variables': 0.10,
}


@dataclass
class FunctionMetrics:
    name: str
    file_path: str
    start_line: int
    end_line: int
    cyclomatic_complexity: int = 0
    cognitive_complexity: int = 0
    lines_of_code: int = 0
    parameter_count: int = 0
    return_points: int = 0
    local_variables: int = 0
    is_private: bool = False
    called_by: Set[str] = field(default_factory=set)
    calls: Set[str] = field(default_factory=set)
    grade: str = 'A'
    suggestions: List[str] = field(default_factory=list)
    git_modifications: int = 0


def get_grade_for_metric(metric_name: str, value: int) -> str:
    thresholds = THRESHOLDS[metric_name]
    for grade in ['A', 'B', 'C', 'D']:
        if value <= thresholds[grade]:
            return grade
    return 'D'


def calculate_overall_grade(metrics: FunctionMetrics) -> str:
    metric_values = {
        'cyclomatic_complexity': metrics.cyclomatic_complexity,
        'cognitive_complexity': metrics.cognitive_complexity,
        'lines_of_code': metrics.lines_of_code,
        'parameter_count': metrics.parameter_count,
        'return_points': metrics.return_points,
        'local_variables': metrics.local_variables,
    }

    grade_scores = {'A': 4, 'B': 3, 'C': 2, 'D': 1}
    weighted_score = 0.0

    for metric, value in metric_values.items():
        grade = get_grade_for_metric(metric, value)
        weighted_score += grade_scores[grade] * WEIGHTS[metric]

    if weighted_score >= 3.5:
        return 'A'
    elif weighted_score >= 2.5:
        return 'B'
    elif weighted_score >= 1.5:
        return 'C'
    else:
        return 'D'


def generate_suggestions(metrics: FunctionMetrics) -> List[str]:
    suggestions = []

    if metrics.cyclomatic_complexity > 10:
        suggestions.append(
            f"圈复杂度 ({metrics.cyclomatic_complexity}) 过高，建议提取子函数拆分逻辑"
        )

    if metrics.cognitive_complexity > 15:
        suggestions.append(
            f"认知复杂度 ({metrics.cognitive_complexity}) 过高，嵌套过深，建议使用提前return或提取子函数"
        )

    if metrics.lines_of_code > 50:
        suggestions.append(
            f"代码行数 ({metrics.lines_of_code}) 过多，建议按职责拆分为多个小函数"
        )

    if metrics.parameter_count > 5:
        suggestions.append(
            f"参数数量 ({metrics.parameter_count}) 过多，建议使用 dataclass 或 NamedTuple 封装参数"
        )

    if metrics.return_points > 4:
        suggestions.append(
            f"返回点 ({metrics.return_points}) 过多，建议合并逻辑减少分支"
        )

    if metrics.local_variables > 8:
        suggestions.append(
            f"局部变量 ({metrics.local_variables}) 过多，建议提取相关逻辑到子函数"
        )

    if not suggestions:
        suggestions.append("函数质量良好，继续保持")

    return suggestions


class ComplexityVisitor(ast.NodeVisitor):
    def __init__(self, source_lines: List[str]):
        self.source_lines = source_lines
        self.functions: Dict[str, FunctionMetrics] = {}
        self.current_function: Optional[FunctionMetrics] = None
        self.call_graph: Dict[str, Set[str]] = defaultdict(set)
        self.all_function_names: Set[str] = set()
        self.all_called_names: Set[str] = set()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._handle_function(node, node.name)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._handle_function(node, node.name)

    def _handle_function(self, node: ast.AST, name: str) -> None:
        is_private = name.startswith('_')
        file_path = getattr(node, '_file_path', '')

        end_line = node.end_lineno or node.lineno
        if hasattr(node, 'decorator_list') and node.decorator_list:
            start_line = node.decorator_list[0].lineno
        else:
            start_line = node.lineno

        func_metrics = FunctionMetrics(
            name=name,
            file_path=file_path,
            start_line=start_line,
            end_line=end_line,
            is_private=is_private,
            parameter_count=len(node.args.args) if hasattr(node, 'args') else 0,
        )

        self.all_function_names.add(name)
        self.current_function = func_metrics

        func_metrics.lines_of_code = self._count_effective_lines(node)
        func_metrics.cyclomatic_complexity = self._calculate_cyclomatic(node)
        func_metrics.cognitive_complexity = self._calculate_cognitive(node)
        func_metrics.return_points = self._count_return_points(node)
        func_metrics.local_variables = self._count_local_variables(node)

        self.generic_visit(node)

        func_metrics.grade = calculate_overall_grade(func_metrics)
        func_metrics.suggestions = generate_suggestions(func_metrics)

        self.functions[name] = func_metrics
        self.current_function = None

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name):
            called_name = node.func.id
            self.all_called_names.add(called_name)
            if self.current_function:
                self.call_graph[self.current_function.name].add(called_name)
                self.current_function.calls.add(called_name)
        elif isinstance(node.func, ast.Attribute):
            self.all_called_names.add(node.func.attr)
            if self.current_function and isinstance(node.func.value, ast.Name):
                called_name = f"{node.func.value.id}.{node.func.attr}"
                self.call_graph[self.current_function.name].add(called_name)
                self.current_function.calls.add(called_name)
        self.generic_visit(node)

    def _count_effective_lines(self, node: ast.AST) -> int:
        if not node.lineno or not node.end_lineno:
            return 0

        count = 0
        for i in range(node.lineno - 1, min(node.end_lineno, len(self.source_lines))):
            line = self.source_lines[i].strip()
            if line and not line.startswith('#'):
                count += 1
        return count

    def _calculate_cyclomatic(self, node: ast.AST) -> int:
        complexity = 1

        class CyclomaticVisitor(ast.NodeVisitor):
            def __init__(self):
                self.complexity = 1

            def visit_If(self, node: ast.If) -> None:
                self.complexity += 1
                self.generic_visit(node)

            def visit_For(self, node: ast.For) -> None:
                self.complexity += 1
                self.generic_visit(node)

            def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
                self.complexity += 1
                self.generic_visit(node)

            def visit_While(self, node: ast.While) -> None:
                self.complexity += 1
                self.generic_visit(node)

            def visit_Try(self, node: ast.Try) -> None:
                self.complexity += len(node.handlers)
                self.generic_visit(node)

            def visit_BoolOp(self, node: ast.BoolOp) -> None:
                self.complexity += len(node.values) - 1
                self.generic_visit(node)

            def visit_comprehension(self, node: ast.comprehension) -> None:
                self.complexity += 1
                self.generic_visit(node)

        visitor = CyclomaticVisitor()
        visitor.visit(node)
        return visitor.complexity

    def _calculate_cognitive(self, node: ast.AST) -> int:
        class CognitiveVisitor(ast.NodeVisitor):
            def __init__(self):
                self.nesting_level = 0
                self.total = 0

            def _visit_nested(self, node: ast.AST, base_cost: int) -> None:
                self.total += base_cost + self.nesting_level
                self.nesting_level += 1
                self.generic_visit(node)
                self.nesting_level -= 1

            def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
                self._visit_nested(node, 1)

            def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
                self._visit_nested(node, 1)

            def visit_If(self, node: ast.If) -> None:
                self._visit_nested(node, 1)

            def visit_For(self, node: ast.For) -> None:
                self._visit_nested(node, 1)

            def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
                self._visit_nested(node, 1)

            def visit_While(self, node: ast.While) -> None:
                self._visit_nested(node, 1)

            def visit_With(self, node: ast.With) -> None:
                self._visit_nested(node, 1)

            def visit_AsyncWith(self, node: ast.AsyncWith) -> None:
                self._visit_nested(node, 1)

            def visit_ClassDef(self, node: ast.ClassDef) -> None:
                self.generic_visit(node)

            def visit_Try(self, node: ast.Try) -> None:
                for handler in node.handlers:
                    self._visit_nested(handler, 1)
                self.generic_visit(node)

            def visit_comprehension(self, node: ast.comprehension) -> None:
                self._visit_nested(node, 1)

        visitor = CognitiveVisitor()
        for child in ast.iter_child_nodes(node):
            visitor.visit(child)
        return visitor.total

    def _count_return_points(self, node: ast.AST) -> int:
        count = 0

        class ReturnVisitor(ast.NodeVisitor):
            def __init__(self):
                self.count = 0

            def visit_Return(self, node: ast.Return) -> None:
                self.count += 1
                self.generic_visit(node)

        visitor = ReturnVisitor()
        for child in ast.iter_child_nodes(node):
            visitor.visit(child)
        return visitor.count

    def _count_local_variables(self, node: ast.AST) -> int:
        variables: Set[str] = set()

        class VariableVisitor(ast.NodeVisitor):
            def __init__(self):
                self.variables: Set[str] = set()

            def visit_Assign(self, node: ast.Assign) -> None:
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        self.variables.add(target.id)
                self.generic_visit(node)

            def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
                if isinstance(node.target, ast.Name):
                    self.variables.add(node.target.id)
                self.generic_visit(node)

            def visit_For(self, node: ast.For) -> None:
                if isinstance(node.target, ast.Name):
                    self.variables.add(node.target.id)
                self.generic_visit(node)

            def visit_With(self, node: ast.With) -> None:
                for item in node.items:
                    if item.optional_vars and isinstance(item.optional_vars, ast.Name):
                        self.variables.add(item.optional_vars.id)
                self.generic_visit(node)

            def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
                if node.name:
                    self.variables.add(node.name)
                self.generic_visit(node)

        visitor = VariableVisitor()
        for child in ast.iter_child_nodes(node):
            if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                visitor.visit(child)
        return len(visitor.variables)


class FunctionAnalyzer:
    def __init__(self, src_path: str):
        self.src_path = src_path
        self.all_functions: Dict[str, FunctionMetrics] = {}
        self.file_functions: Dict[str, Dict[str, FunctionMetrics]] = defaultdict(dict)
        self.call_graph: Dict[str, Set[str]] = defaultdict(set)
        self.reverse_call_graph: Dict[str, Set[str]] = defaultdict(set)
        self.all_called_names: Set[str] = set()
        self.python_files: List[str] = []

    def analyze(self) -> None:
        self.python_files = self._find_python_files()

        for file_path in self.python_files:
            self._analyze_file(file_path)

        self._build_call_relationships()

    def _find_python_files(self) -> List[str]:
        python_files = []
        if os.path.isfile(self.src_path):
            if self.src_path.endswith('.py'):
                python_files.append(self.src_path)
        else:
            for root, dirs, files in os.walk(self.src_path):
                dirs[:] = [d for d in dirs if not d.startswith('.') and d not in {'venv', '__pycache__', 'build', 'dist'}]
                for file in files:
                    if file.endswith('.py'):
                        python_files.append(os.path.join(root, file))
        return sorted(python_files)

    def _analyze_file(self, file_path: str) -> None:
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                source = f.read()
                source_lines = source.splitlines()

            tree = ast.parse(source, filename=file_path)

            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    setattr(node, '_file_path', file_path)

            visitor = ComplexityVisitor(source_lines)
            visitor.visit(tree)

            self.all_called_names.update(visitor.all_called_names)

            for func_name, metrics in visitor.functions.items():
                metrics.file_path = file_path
                self.all_functions[f"{file_path}:{func_name}"] = metrics
                self.file_functions[file_path][func_name] = metrics

                for called in visitor.call_graph[func_name]:
                    self.call_graph[f"{file_path}:{func_name}"].add(f"{file_path}:{called}")

        except SyntaxError as e:
            print(Colors.wrap(f"语法错误: {file_path}: {e}", Colors.RED), file=sys.stderr)
        except Exception as e:
            print(Colors.wrap(f"分析错误: {file_path}: {e}", Colors.RED), file=sys.stderr)

    def _build_call_relationships(self) -> None:
        for caller, callees in self.call_graph.items():
            for callee in callees:
                self.reverse_call_graph[callee].add(caller)
                if callee in self.all_functions:
                    self.all_functions[callee].called_by.add(caller)

    def find_unused_private_functions(self) -> List[FunctionMetrics]:
        unused = []
        for key, func in self.all_functions.items():
            if func.is_private and func.name not in self.all_called_names:
                unused.append(func)
        return unused


class GitHotspotAnalyzer:
    def __init__(self, src_path: str):
        self.src_path = src_path
        self.file_modifications: Dict[str, int] = defaultdict(int)
        self._python_files: List[str] = []

    def analyze(self, max_commits: int = 100, python_files: Optional[List[str]] = None) -> None:
        if python_files:
            self._python_files = python_files
        else:
            self._python_files = self._find_python_files()

        if not os.path.isdir(self.src_path):
            working_dir = os.path.dirname(self.src_path)
        else:
            working_dir = self.src_path

        for file_path in self._python_files:
            try:
                rel_path = os.path.relpath(file_path, working_dir)
                result = subprocess.run(
                    ['git', 'log', '--follow', '--oneline', f'-{max_commits}', '--', rel_path],
                    cwd=working_dir,
                    capture_output=True,
                    text=True,
                    timeout=30
                )

                if result.returncode == 0:
                    count = len([line for line in result.stdout.splitlines() if line.strip()])
                    abs_path = os.path.abspath(file_path)
                    self.file_modifications[abs_path] = count
            except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError):
                continue

    def _find_python_files(self) -> List[str]:
        python_files = []
        if os.path.isfile(self.src_path):
            if self.src_path.endswith('.py'):
                python_files.append(self.src_path)
        else:
            for root, dirs, files in os.walk(self.src_path):
                dirs[:] = [d for d in dirs if not d.startswith('.') and d not in {'venv', '__pycache__', 'build', 'dist'}]
                for file in files:
                    if file.endswith('.py'):
                        python_files.append(os.path.join(root, file))
        return python_files

    def get_modification_count(self, file_path: str) -> int:
        abs_path = os.path.abspath(file_path)
        return self.file_modifications.get(abs_path, 0)


class ReportGenerator:
    def __init__(self, analyzer: FunctionAnalyzer, git_analyzer: GitHotspotAnalyzer):
        self.analyzer = analyzer
        self.git_analyzer = git_analyzer
        self._update_git_modifications()

    def _update_git_modifications(self) -> None:
        for key, func in self.analyzer.all_functions.items():
            func.git_modifications = self.git_analyzer.get_modification_count(func.file_path)

    def print_color_report(self) -> None:
        self._print_header()
        self._print_function_summary()
        self._print_detailed_analysis()
        self._print_call_analysis()
        self._print_hotspot_analysis()
        self._print_overall_summary()

    def _print_header(self) -> None:
        print(Colors.wrap("=" * 80, Colors.CYAN))
        print(Colors.wrap("Python 函数复杂度分析与重构建议工具", Colors.BOLD + Colors.CYAN))
        print(Colors.wrap("=" * 80, Colors.CYAN))
        print()

    def _print_function_summary(self) -> None:
        print(Colors.wrap("📊 函数质量概览", Colors.BOLD + Colors.BLUE))
        print("-" * 80)

        header = f"{'函数名':<30} {'文件':<25} {'圈复杂度':>8} {'认知复杂度':>10} {'行数':>6} {'参数':>4} {'评级':>4}"
        print(Colors.wrap(header, Colors.GRAY))
        print("-" * 80)

        sorted_funcs = sorted(
            self.analyzer.all_functions.values(),
            key=lambda x: (x.grade, -x.cyclomatic_complexity)
        )

        for func in sorted_funcs:
            file_name = os.path.basename(func.file_path)
            grade_color = self._get_grade_color(func.grade)
            grade_display = Colors.wrap(func.grade, grade_color + Colors.BOLD)

            line = f"{func.name:<30} {file_name:<25} {func.cyclomatic_complexity:>8} {func.cognitive_complexity:>10} {func.lines_of_code:>6} {func.parameter_count:>4} {grade_display:>8}"
            print(line)
        print()

    def _print_detailed_analysis(self) -> None:
        print(Colors.wrap("🔍 详细分析与重构建议", Colors.BOLD + Colors.BLUE))
        print("-" * 80)

        sorted_funcs = sorted(
            self.analyzer.all_functions.values(),
            key=lambda x: (x.grade, -x.cognitive_complexity)
        )

        for func in sorted_funcs:
            self._print_function_detail(func)
        print()

    def _print_function_detail(self, func: FunctionMetrics) -> None:
        grade_color = self._get_grade_color(func.grade)
        file_display = f"{func.file_path}:{func.start_line}"

        print(Colors.wrap(f"\n▼ {func.name}", Colors.BOLD + Colors.MAGENTA))
        print(f"  📁 文件: {file_display}")
        print(f"  ⭐ 评级: {Colors.wrap(func.grade, grade_color + Colors.BOLD)}")
        print(f"  📐 圈复杂度: {self._format_metric('cyclomatic_complexity', func.cyclomatic_complexity)}")
        print(f"  🧠 认知复杂度: {self._format_metric('cognitive_complexity', func.cognitive_complexity)}")
        print(f"  📝 代码行数: {self._format_metric('lines_of_code', func.lines_of_code)}")
        print(f"  🔧 参数数量: {self._format_metric('parameter_count', func.parameter_count)}")
        print(f"  ↩️  返回点: {self._format_metric('return_points', func.return_points)}")
        print(f"  📦 局部变量: {self._format_metric('local_variables', func.local_variables)}")

        print(f"  💡 重构建议:")
        for suggestion in func.suggestions:
            icon = "✅" if suggestion == "函数质量良好，继续保持" else "🔧"
            color = Colors.GREEN if suggestion == "函数质量良好，继续保持" else Colors.YELLOW
            print(f"     {icon} {Colors.wrap(suggestion, color)}")

        if func.called_by:
            print(f"  👥 被调用: {', '.join(k.split(':')[-1] for k in func.called_by)}")
        if func.calls:
            print(f"  📞 调用: {', '.join(func.calls)}")

    def _print_call_analysis(self) -> None:
        print(Colors.wrap("📞 调用关系分析", Colors.BOLD + Colors.BLUE))
        print("-" * 80)

        unused_private = self.analyzer.find_unused_private_functions()
        if unused_private:
            print(Colors.wrap(f"\n⚠️  发现 {len(unused_private)} 个未被调用的私有函数:", Colors.YELLOW))
            for func in unused_private:
                print(f"   - {func.name} ({func.file_path}:{func.start_line})")
            print(Colors.wrap("   建议: 考虑删除这些未使用的函数以简化代码库", Colors.GRAY))
        else:
            print(Colors.wrap("✅ 所有私有函数均被使用", Colors.GREEN))
        print()

    def _print_hotspot_analysis(self) -> None:
        print(Colors.wrap("🔥 热点函数分析 (高复杂度 + 高改动)", Colors.BOLD + Colors.BLUE))
        print("-" * 80)

        hotspots = []
        for func in self.analyzer.all_functions.values():
            hotspot_score = func.cyclomatic_complexity + func.cognitive_complexity + func.git_modifications * 5
            if func.cyclomatic_complexity > 10 or func.cognitive_complexity > 15:
                hotspots.append((func, hotspot_score))

        hotspots.sort(key=lambda x: x[1], reverse=True)

        if hotspots:
            print(Colors.wrap(f"\n⚠️  发现 {len(hotspots)} 个潜在热点函数:", Colors.YELLOW))
            for func, score in hotspots[:10]:
                file_name = os.path.basename(func.file_path)
                print(f"   {Colors.wrap(func.name, Colors.BOLD + Colors.RED)} - "
                      f"圈复杂度: {func.cyclomatic_complexity}, "
                      f"认知复杂度: {func.cognitive_complexity}, "
                      f"Git改动: {func.git_modifications}次, "
                      f"文件: {file_name}:{func.start_line}")
                print(f"   {Colors.wrap('建议: 优先重构此函数以降低维护成本', Colors.GRAY)}")
        else:
            print(Colors.wrap("✅ 未发现高复杂度热点函数", Colors.GREEN))
        print()

    def _print_overall_summary(self) -> None:
        print(Colors.wrap("📈 总体统计", Colors.BOLD + Colors.BLUE))
        print("-" * 80)

        grade_counts: Dict[str, int] = defaultdict(int)
        for func in self.analyzer.all_functions.values():
            grade_counts[func.grade] += 1

        total = len(self.analyzer.all_functions)
        print(f"  总函数数: {total}")

        grade_icons = {'A': '🟢', 'B': '🔵', 'C': '🟡', 'D': '🔴'}
        for grade in ['A', 'B', 'C', 'D']:
            count = grade_counts.get(grade, 0)
            percent = (count / total * 100) if total > 0 else 0
            bar_length = int(percent / 2)
            color = self._get_grade_color(grade)
            bar = Colors.wrap('█' * bar_length, color)
            print(f"  {grade_icons[grade]} {grade}级: {count:>3} ({percent:>5.1f}%) {bar}")

        avg_cyclomatic = sum(f.cyclomatic_complexity for f in self.analyzer.all_functions.values()) / max(total, 1)
        avg_cognitive = sum(f.cognitive_complexity for f in self.analyzer.all_functions.values()) / max(total, 1)
        avg_loc = sum(f.lines_of_code for f in self.analyzer.all_functions.values()) / max(total, 1)

        print(f"\n  📐 平均圈复杂度: {avg_cyclomatic:.1f}")
        print(f"  🧠 平均认知复杂度: {avg_cognitive:.1f}")
        print(f"  📝 平均函数行数: {avg_loc:.1f}")

        d_count = grade_counts.get('D', 0)
        if d_count > 0:
            print(f"\n{Colors.wrap(f'⚠️  有 {d_count} 个D级函数需要立即重构', Colors.RED + Colors.BOLD)}")

        print()
        print(Colors.wrap("=" * 80, Colors.CYAN))

    def _get_grade_color(self, grade: str) -> str:
        return {'A': Colors.GREEN, 'B': Colors.BLUE, 'C': Colors.YELLOW, 'D': Colors.RED}.get(grade, Colors.GRAY)

    def _format_metric(self, metric_name: str, value: int) -> str:
        grade = get_grade_for_metric(metric_name, value)
        color = self._get_grade_color(grade)
        return Colors.wrap(str(value), color)

    def generate_json(self, output_file: Optional[str] = None) -> Dict:
        result = {
            'summary': self._build_summary(),
            'functions': [self._function_to_dict(f) for f in self.analyzer.all_functions.values()],
            'unused_private_functions': [
                self._function_to_dict(f) for f in self.analyzer.find_unused_private_functions()
            ],
            'hotspots': self._build_hotspots(),
        }

        if output_file:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)

        return result

    def _build_summary(self) -> Dict:
        grade_counts: Dict[str, int] = defaultdict(int)
        for func in self.analyzer.all_functions.values():
            grade_counts[func.grade] += 1

        total = len(self.analyzer.all_functions)
        return {
            'total_functions': total,
            'grade_distribution': dict(grade_counts),
            'average_cyclomatic_complexity': round(
                sum(f.cyclomatic_complexity for f in self.analyzer.all_functions.values()) / max(total, 1), 2
            ),
            'average_cognitive_complexity': round(
                sum(f.cognitive_complexity for f in self.analyzer.all_functions.values()) / max(total, 1), 2
            ),
            'average_lines_of_code': round(
                sum(f.lines_of_code for f in self.analyzer.all_functions.values()) / max(total, 1), 2
            ),
        }

    def _function_to_dict(self, func: FunctionMetrics) -> Dict:
        return {
            'name': func.name,
            'file_path': func.file_path,
            'start_line': func.start_line,
            'end_line': func.end_line,
            'cyclomatic_complexity': func.cyclomatic_complexity,
            'cognitive_complexity': func.cognitive_complexity,
            'lines_of_code': func.lines_of_code,
            'parameter_count': func.parameter_count,
            'return_points': func.return_points,
            'local_variables': func.local_variables,
            'is_private': func.is_private,
            'grade': func.grade,
            'suggestions': func.suggestions,
            'called_by': list(func.called_by),
            'calls': list(func.calls),
            'git_modifications': func.git_modifications,
        }

    def _build_hotspots(self) -> List[Dict]:
        hotspots = []
        for func in self.analyzer.all_functions.values():
            if func.cyclomatic_complexity > 10 or func.cognitive_complexity > 15:
                hotspots.append(self._function_to_dict(func))
        hotspots.sort(key=lambda x: x['cognitive_complexity'] + x['cyclomatic_complexity'], reverse=True)
        return hotspots


def main():
    parser = argparse.ArgumentParser(
        description='Python函数复杂度分析与重构建议工具',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument('--src', required=True, help='要分析的源文件或目录路径')
    parser.add_argument('--json', help='输出JSON结果到指定文件')
    parser.add_argument('--no-color', action='store_true', help='禁用彩色输出')
    parser.add_argument('--max-commits', type=int, default=100, help='Git历史分析的最大提交数')

    args = parser.parse_args()

    if args.no_color:
        for attr in ['RESET', 'BOLD', 'RED', 'GREEN', 'YELLOW', 'BLUE', 'MAGENTA', 'CYAN', 'GRAY']:
            setattr(Colors, attr, '')
        Colors.wrap = lambda text, color: text

    if not os.path.exists(args.src):
        print(Colors.wrap(f"错误: 路径不存在: {args.src}", Colors.RED), file=sys.stderr)
        sys.exit(1)

    print(Colors.wrap(f"正在分析: {args.src}", Colors.CYAN))

    analyzer = FunctionAnalyzer(args.src)
    analyzer.analyze()

    git_analyzer = GitHotspotAnalyzer(args.src)
    git_analyzer.analyze(max_commits=args.max_commits, python_files=analyzer.python_files)

    report = ReportGenerator(analyzer, git_analyzer)
    report.print_color_report()

    if args.json:
        json_result = report.generate_json(args.json)
        print(Colors.wrap(f"\nJSON结果已保存到: {args.json}", Colors.GREEN))

    if not analyzer.all_functions:
        print(Colors.wrap("\n警告: 未找到任何Python函数", Colors.YELLOW))
        sys.exit(0)

    d_count = sum(1 for f in analyzer.all_functions.values() if f.grade == 'D')
    if d_count > 0:
        sys.exit(1)


if __name__ == '__main__':
    main()
