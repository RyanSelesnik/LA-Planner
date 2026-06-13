cmake_minimum_required(VERSION 2.8.3)
project(pose_utils)

set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -I$ENV{CONDA_PREFIX}/include")

find_package(catkin REQUIRED COMPONENTS
  #armadillo
  roscpp
)

catkin_package(
  INCLUDE_DIRS include
  LIBRARIES pose_utils
  CATKIN_DEPENDS
#  DEPENDS system_lib
)

find_package(Armadillo REQUIRED)
if(NOT ARMADILLO_INCLUDE_DIRS)
  set(ARMADILLO_INCLUDE_DIRS ${ARMADILLO_INCLUDE_DIR})
endif()
if(NOT ARMADILLO_LIBRARIES)
  set(ARMADILLO_LIBRARIES ${ARMADILLO_LIBRARY})
endif()
if(NOT ARMADILLO_LIBRARIES AND DEFINED ENV{CONDA_PREFIX})
  set(ARMADILLO_LIBRARIES $ENV{CONDA_PREFIX}/lib/libarmadillo.dylib)
endif()

include_directories(
    ${catkin_INCLUDE_DIRS}
    ${ARMADILLO_INCLUDE_DIRS}
    include
    )

add_library(pose_utils
   src/pose_utils.cpp)

target_link_libraries(pose_utils ${ARMADILLO_LIBRARIES} ${catkin_LIBRARIES})
