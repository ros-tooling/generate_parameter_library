#!/usr/bin/env python3

# Copyright 2026 PhysicalFleet
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are met:
#
#    * Redistributions of source code must retain the above copyright
#      notice, this list of conditions and the following disclaimer.
#
#    * Redistributions in binary form must reproduce the above copyright
#      notice, this list of conditions and the following disclaimer in the
#      documentation and/or other materials provided with the distribution.
#
#    * Neither the name of the copyright holder nor the names of its
#      contributors may be used to endorse or promote products derived from
#      this software without specific prior written permission.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
# ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE
# LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
# CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
# SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
# INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
# CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
# ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
# POSSIBILITY OF SUCH DAMAGE.

import array
import math
import os

import pytest
import rclpy
from rclpy.node import Node

from generate_parameter_module_example.admittance_parameters import (
    admittance_controller,
)


def test_to_dict_returns_nested_defaults():
    params_dict = admittance_controller.Params().to_dict()

    assert params_dict['interpolation_mode'] == 'spline'
    assert params_dict['joints'] == ['joint1', 'joint2', 'joint3']
    assert params_dict['fixed_string_no_default'] is None
    assert params_dict['pid'] == {'rate': 0.005}
    assert params_dict['ft_sensor'] == {
        'name': None,
        'filter_coefficient': 0.005,
        'frame': {'id': None, 'external': False},
    }
    assert math.isnan(params_dict['gravity_compensation']['CoG']['force'])
    assert 'stamp_' not in params_dict


def test_to_dict_returns_enum_values_as_strings():
    params_dict = admittance_controller.Params().to_dict()

    assert type(params_dict['control_mode']) is str
    assert params_dict['control_mode'] == 'position'


def test_to_dict_includes_mapped_entries():
    params = admittance_controller.Params()
    params.pid.add_entry('joint1').p = 2.0
    params.add_entry('joint1').add_entry('x').weight = 0.5

    params_dict = params.to_dict()

    assert params_dict['pid'] == {
        'rate': 0.005,
        'joint1': {'p': 2.0, 'i': 1.0, 'd': 1.0},
    }
    assert params_dict['joint1'] == {'x': {'weight': 0.5, 'limit': [0.0, 0.0, 0.0]}}


def test_to_dict_copies_arrays():
    params = admittance_controller.Params()
    # rclpy returns double and integer array parameters as array.array
    params.fixed_array = array.array('d', [1.0, 2.0])

    params_dict = params.to_dict()
    params_dict['fixed_array'].append(3.0)
    params_dict['joints'].append('joint4')

    assert params_dict['fixed_array'] == [1.0, 2.0, 3.0]
    assert list(params.fixed_array) == [1.0, 2.0]
    assert params.joints == ['joint1', 'joint2', 'joint3']


def test_map_keys_cannot_hide_struct_members():
    params = admittance_controller.Params()

    # the root Params holds the entries of __map_joints
    with pytest.raises(ValueError, match="map entry 'to_dict'.*Params struct"):
        params.add_entry('to_dict')
    with pytest.raises(ValueError, match="map entry 'add_entry'"):
        params.pid.add_entry('add_entry')
    # fields are instance attributes, so they are checked on the value
    with pytest.raises(ValueError, match="map entry 'joints'"):
        params.add_entry('joints')
    with pytest.raises(ValueError, match="map entry 'interpolation_mode'"):
        params.add_entry('interpolation_mode')
    with pytest.raises(ValueError, match="map entry 'rate'"):
        params.pid.add_entry('rate')

    assert params.to_dict()['pid'] == {'rate': 0.005}
    assert params.joints == ['joint1', 'joint2', 'joint3']
    assert params.interpolation_mode == 'spline'
    assert 'to_dict' not in params.to_dict()


def test_add_entry_returns_the_existing_entry():
    params = admittance_controller.Params()
    params.pid.add_entry('joint1').p = 2.0

    # a parameter refresh adds the same entries again
    assert params.pid.add_entry('joint1').p == 2.0
    assert params.pid.get_entry('joint1') is params.pid.add_entry('joint1')


@pytest.mark.parametrize('joint', ['to_dict', 'interpolation_mode'])
def test_listener_rejects_a_joint_named_like_a_member(joint):
    config = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        '..',
        'config',
        'implementation.yaml',
    )
    context = rclpy.Context()
    rclpy.init(
        args=['--ros-args', '--params-file', config, '-p', f'joints:=[{joint}]'],
        context=context,
    )
    try:
        node = Node(
            'admittance_controller',
            context=context,
            automatically_declare_parameters_from_overrides=True,
        )
        try:
            with pytest.raises(ValueError, match=f"map entry '{joint}'"):
                admittance_controller.ParamListener(node)
        finally:
            node.destroy_node()
    finally:
        rclpy.shutdown(context=context)
