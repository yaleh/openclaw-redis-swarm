#!/bin/bash
# 快速验证 Redis Swarm 工具
# 运行所有测试并显示通过率

set -e

cd "$(dirname "$0")/.."

echo "=========================================="
echo "Redis Swarm - TDD 验证"
echo "=========================================="
echo ""

echo "运行测试套件..."
python3 -c "
import unittest
import sys

loader = unittest.TestLoader()
suite = loader.discover('tests', pattern='test_*.py')
runner = unittest.TextTestRunner(verbosity=0)
result = runner.run(suite)

pass_rate = (result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100 if result.testsRun > 0 else 0

print(f'\n==========================================')
print(f'测试通过率: {pass_rate:.1f}%')
print(f'通过: {result.testsRun - len(result.failures) - len(result.errors)} / {result.testsRun}')
print(f'==========================================')

if pass_rate >= 80:
    print('✅ PASS - 通过率 >= 80%')
    sys.exit(0)
else:
    print('❌ FAIL - 通过率 < 80%')
    sys.exit(1)
"
