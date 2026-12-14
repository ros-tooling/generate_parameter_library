# Copyright 2026 Generate Parameter Library Contributors
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Text bounds of a numeric parameter are expressions, not string literals.

The descriptor range already emitted `bounds<>: [limits::min, limits::max]` as
written, but the validator call quoted both names, so the header did not compile.
"""

import re

from generate_parameter_library_py.generate_cpp_header import run as run_cpp
from generate_parameter_library_py.generate_python_module import run as run_python
from generate_parameter_library_py.validate_config import validate

DEFINITION = """
expression_test:
  gain:
    type: double
    default_value: 0.0
    validation:
      bounds<>: [limits::gain_min, limits::gain_max]
  count:
    type: int
    default_value: 1
    validation:
      gt_eq<>: [limits::count_min]
      lt<>: [8]
  weights:
    type: double_array
    default_value: [0.5]
    validation:
      element_bounds<>: [0.0, limits::weight_max]
  mode:
    type: string
    default_value: "limits::gain_min"
    validation:
      one_of<>: [["limits::gain_min", "fast"]]
  checked_by_cpp:
    type: double
    default_value: 0.0
    validation:
      "my_project::near<>": ["limits::gain_min"]
"""

PYTHON_DEFINITION = """
expression_test:
  gain:
    type: double
    default_value: 0.0
    validation:
      bounds<>: [GAIN_MIN, GAIN_MAX]
"""


def generate(run, tmp_path, name, text=DEFINITION):
    definition = tmp_path / 'parameters.yaml'
    definition.write_text(text)
    output = tmp_path / name
    run(str(output), str(definition), '')
    return output.read_text()


def test_cpp_bounds_are_emitted_as_expressions(tmp_path):
    header = generate(run_cpp, tmp_path, 'expression_test.hpp')

    # Every validator is called twice, once to declare and once to update.
    for call in (
        'bounds<double>(param, limits::gain_min, limits::gain_max)',
        'gt_eq<int64_t>(param, limits::count_min)',
        'lt<int64_t>(param, 8)',
        'element_bounds<double>(param, 0.0, limits::weight_max)',
    ):
        assert header.count(call) == 2, call
    assert '"limits::gain_max"' not in header
    assert '"limits::count_min"' not in header
    assert '"limits::weight_max"' not in header


def test_cpp_validator_call_matches_the_descriptor_range(tmp_path):
    header = generate(run_cpp, tmp_path, 'expression_test.hpp')

    assert 'floating_point_range.at(0).from_value = limits::gain_min;' in header
    assert 'floating_point_range.at(0).to_value = limits::gain_max;' in header
    assert 'integer_range.at(0).from_value = limits::count_min;' in header


def test_cpp_text_stays_quoted_where_it_is_a_value(tmp_path):
    header = generate(run_cpp, tmp_path, 'expression_test.hpp')

    # A string parameter compares against text.
    assert re.search(
        r'one_of<std::string>\(param, \{"limits::gain_min", "fast"\}\)', header
    )
    # A custom validator may take text, whatever the parameter type is.
    assert 'my_project::near<double>(param, "limits::gain_min")' in header


def test_python_bounds_are_emitted_as_expressions(tmp_path):
    module = generate(run_python, tmp_path, 'expression_test.py', PYTHON_DEFINITION)

    assert module.count('ParameterValidators.bounds(param, GAIN_MIN, GAIN_MAX)') == 2
    assert '"GAIN_MIN"' not in module
    compile(module, 'expression_test.py', 'exec')


def test_config_validation_skips_expression_bounds_with_a_warning(tmp_path):
    definition = tmp_path / 'parameters.yaml'
    definition.write_text(DEFINITION)
    config = tmp_path / 'config.yaml'
    config.write_text(
        """expression_test:
  ros__parameters:
    gain: 3.0
    count: 9
"""
    )

    diagnostics = validate([str(definition)], [str(config)])

    by_severity = {}
    for diagnostic in diagnostics:
        by_severity.setdefault(diagnostic.severity, []).append(diagnostic.message)
    # The literal bound of `count` is still enforced.
    assert len(by_severity['ERROR']) == 1
    assert 'count' in by_severity['ERROR'][0]
    assert any(
        'bounds<>' in message and 'cannot be evaluated' in message
        for message in by_severity['WARNING']
    )
    assert any('gt_eq<>' in message for message in by_severity['WARNING'])
