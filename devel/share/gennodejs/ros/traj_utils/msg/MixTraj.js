// Auto-generated. Do not edit!

// (in-package traj_utils.msg)


"use strict";

const _serializer = _ros_msg_utils.Serialize;
const _arraySerializer = _serializer.Array;
const _deserializer = _ros_msg_utils.Deserialize;
const _arrayDeserializer = _deserializer.Array;
const _finder = _ros_msg_utils.Find;
const _getByteLength = _ros_msg_utils.getByteLength;
let geometry_msgs = _finder('geometry_msgs');

//-----------------------------------------------------------

class MixTraj {
  constructor(initObj={}) {
    if (initObj === null) {
      // initObj === null is a special case for deserialization where we don't initialize fields
      this.bspline_degree = null;
      this.traj_id = null;
      this.start_time = null;
      this.real_traj_duration = null;
      this.knots = null;
      this.pos_pts = null;
      this.minco_order = null;
      this.coef_yaw = null;
      this.duration_yaw = null;
    }
    else {
      if (initObj.hasOwnProperty('bspline_degree')) {
        this.bspline_degree = initObj.bspline_degree
      }
      else {
        this.bspline_degree = 0;
      }
      if (initObj.hasOwnProperty('traj_id')) {
        this.traj_id = initObj.traj_id
      }
      else {
        this.traj_id = 0;
      }
      if (initObj.hasOwnProperty('start_time')) {
        this.start_time = initObj.start_time
      }
      else {
        this.start_time = {secs: 0, nsecs: 0};
      }
      if (initObj.hasOwnProperty('real_traj_duration')) {
        this.real_traj_duration = initObj.real_traj_duration
      }
      else {
        this.real_traj_duration = 0.0;
      }
      if (initObj.hasOwnProperty('knots')) {
        this.knots = initObj.knots
      }
      else {
        this.knots = [];
      }
      if (initObj.hasOwnProperty('pos_pts')) {
        this.pos_pts = initObj.pos_pts
      }
      else {
        this.pos_pts = [];
      }
      if (initObj.hasOwnProperty('minco_order')) {
        this.minco_order = initObj.minco_order
      }
      else {
        this.minco_order = 0;
      }
      if (initObj.hasOwnProperty('coef_yaw')) {
        this.coef_yaw = initObj.coef_yaw
      }
      else {
        this.coef_yaw = [];
      }
      if (initObj.hasOwnProperty('duration_yaw')) {
        this.duration_yaw = initObj.duration_yaw
      }
      else {
        this.duration_yaw = [];
      }
    }
  }

  static serialize(obj, buffer, bufferOffset) {
    // Serializes a message object of type MixTraj
    // Serialize message field [bspline_degree]
    bufferOffset = _serializer.int32(obj.bspline_degree, buffer, bufferOffset);
    // Serialize message field [traj_id]
    bufferOffset = _serializer.int64(obj.traj_id, buffer, bufferOffset);
    // Serialize message field [start_time]
    bufferOffset = _serializer.time(obj.start_time, buffer, bufferOffset);
    // Serialize message field [real_traj_duration]
    bufferOffset = _serializer.float64(obj.real_traj_duration, buffer, bufferOffset);
    // Serialize message field [knots]
    bufferOffset = _arraySerializer.float64(obj.knots, buffer, bufferOffset, null);
    // Serialize message field [pos_pts]
    // Serialize the length for message field [pos_pts]
    bufferOffset = _serializer.uint32(obj.pos_pts.length, buffer, bufferOffset);
    obj.pos_pts.forEach((val) => {
      bufferOffset = geometry_msgs.msg.Point.serialize(val, buffer, bufferOffset);
    });
    // Serialize message field [minco_order]
    bufferOffset = _serializer.uint8(obj.minco_order, buffer, bufferOffset);
    // Serialize message field [coef_yaw]
    bufferOffset = _arraySerializer.float32(obj.coef_yaw, buffer, bufferOffset, null);
    // Serialize message field [duration_yaw]
    bufferOffset = _arraySerializer.float32(obj.duration_yaw, buffer, bufferOffset, null);
    return bufferOffset;
  }

  static deserialize(buffer, bufferOffset=[0]) {
    //deserializes a message object of type MixTraj
    let len;
    let data = new MixTraj(null);
    // Deserialize message field [bspline_degree]
    data.bspline_degree = _deserializer.int32(buffer, bufferOffset);
    // Deserialize message field [traj_id]
    data.traj_id = _deserializer.int64(buffer, bufferOffset);
    // Deserialize message field [start_time]
    data.start_time = _deserializer.time(buffer, bufferOffset);
    // Deserialize message field [real_traj_duration]
    data.real_traj_duration = _deserializer.float64(buffer, bufferOffset);
    // Deserialize message field [knots]
    data.knots = _arrayDeserializer.float64(buffer, bufferOffset, null)
    // Deserialize message field [pos_pts]
    // Deserialize array length for message field [pos_pts]
    len = _deserializer.uint32(buffer, bufferOffset);
    data.pos_pts = new Array(len);
    for (let i = 0; i < len; ++i) {
      data.pos_pts[i] = geometry_msgs.msg.Point.deserialize(buffer, bufferOffset)
    }
    // Deserialize message field [minco_order]
    data.minco_order = _deserializer.uint8(buffer, bufferOffset);
    // Deserialize message field [coef_yaw]
    data.coef_yaw = _arrayDeserializer.float32(buffer, bufferOffset, null)
    // Deserialize message field [duration_yaw]
    data.duration_yaw = _arrayDeserializer.float32(buffer, bufferOffset, null)
    return data;
  }

  static getMessageSize(object) {
    let length = 0;
    length += 8 * object.knots.length;
    length += 24 * object.pos_pts.length;
    length += 4 * object.coef_yaw.length;
    length += 4 * object.duration_yaw.length;
    return length + 45;
  }

  static datatype() {
    // Returns string type for a message object
    return 'traj_utils/MixTraj';
  }

  static md5sum() {
    //Returns md5sum for a message object
    return '71d249821d0b82ecfdcb6855ed84400e';
  }

  static messageDefinition() {
    // Returns full string definition for message
    return `
    int32 bspline_degree
    int64 traj_id
    time start_time
    
    float64 real_traj_duration
    
    float64[] knots
    geometry_msgs/Point[] pos_pts
    
    uint8 minco_order
    
    float32[] coef_yaw
    float32[] duration_yaw
    
    ================================================================================
    MSG: geometry_msgs/Point
    # This contains the position of a point in free space
    float64 x
    float64 y
    float64 z
    
    `;
  }

  static Resolve(msg) {
    // deep-construct a valid message object instance of whatever was passed in
    if (typeof msg !== 'object' || msg === null) {
      msg = {};
    }
    const resolved = new MixTraj(null);
    if (msg.bspline_degree !== undefined) {
      resolved.bspline_degree = msg.bspline_degree;
    }
    else {
      resolved.bspline_degree = 0
    }

    if (msg.traj_id !== undefined) {
      resolved.traj_id = msg.traj_id;
    }
    else {
      resolved.traj_id = 0
    }

    if (msg.start_time !== undefined) {
      resolved.start_time = msg.start_time;
    }
    else {
      resolved.start_time = {secs: 0, nsecs: 0}
    }

    if (msg.real_traj_duration !== undefined) {
      resolved.real_traj_duration = msg.real_traj_duration;
    }
    else {
      resolved.real_traj_duration = 0.0
    }

    if (msg.knots !== undefined) {
      resolved.knots = msg.knots;
    }
    else {
      resolved.knots = []
    }

    if (msg.pos_pts !== undefined) {
      resolved.pos_pts = new Array(msg.pos_pts.length);
      for (let i = 0; i < resolved.pos_pts.length; ++i) {
        resolved.pos_pts[i] = geometry_msgs.msg.Point.Resolve(msg.pos_pts[i]);
      }
    }
    else {
      resolved.pos_pts = []
    }

    if (msg.minco_order !== undefined) {
      resolved.minco_order = msg.minco_order;
    }
    else {
      resolved.minco_order = 0
    }

    if (msg.coef_yaw !== undefined) {
      resolved.coef_yaw = msg.coef_yaw;
    }
    else {
      resolved.coef_yaw = []
    }

    if (msg.duration_yaw !== undefined) {
      resolved.duration_yaw = msg.duration_yaw;
    }
    else {
      resolved.duration_yaw = []
    }

    return resolved;
    }
};

module.exports = MixTraj;
