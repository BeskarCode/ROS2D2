// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
// Numbers written and rounded as the Python IMU node does, so the status JSON and imu.yaml come
// out the same: py_float = repr(float), py_round = round(x, n) (ties to even, on the exact value).
#pragma once

#include <string>
#include <vector>

namespace r2imu
{

/** repr() of a Python float: the fewest digits that read back as the same double; fixed when the
    exponent is -4..15, else 1e-05 style; ".0" on a whole number; "-0.0". inf/nan as Python. */
std::string py_float(double v);

/** How PyYAML writes a float: repr, with ".0" put before an exponent that has no point (1.0e-05). */
std::string yaml_float(double v);

/** sum() of floats as CPython 3.12+ adds them (Neumaier's compensated sum): the levelling's means
    land on the same last bit, and round() on the same side of a half. */
double py_sum(const std::vector<double> & xs);

/** round(v, ndigits) as Python 3 rounds floats. */
double py_round(double v, int ndigits);

}  // namespace r2imu
