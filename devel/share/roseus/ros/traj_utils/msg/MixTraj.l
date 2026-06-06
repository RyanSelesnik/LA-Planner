;; Auto-generated. Do not edit!


(when (boundp 'traj_utils::MixTraj)
  (if (not (find-package "TRAJ_UTILS"))
    (make-package "TRAJ_UTILS"))
  (shadow 'MixTraj (find-package "TRAJ_UTILS")))
(unless (find-package "TRAJ_UTILS::MIXTRAJ")
  (make-package "TRAJ_UTILS::MIXTRAJ"))

(in-package "ROS")
;;//! \htmlinclude MixTraj.msg.html
(if (not (find-package "GEOMETRY_MSGS"))
  (ros::roseus-add-msgs "geometry_msgs"))


(defclass traj_utils::MixTraj
  :super ros::object
  :slots (_bspline_degree _traj_id _start_time _real_traj_duration _knots _pos_pts _minco_order _coef_yaw _duration_yaw ))

(defmethod traj_utils::MixTraj
  (:init
   (&key
    ((:bspline_degree __bspline_degree) 0)
    ((:traj_id __traj_id) 0)
    ((:start_time __start_time) (instance ros::time :init))
    ((:real_traj_duration __real_traj_duration) 0.0)
    ((:knots __knots) (make-array 0 :initial-element 0.0 :element-type :float))
    ((:pos_pts __pos_pts) ())
    ((:minco_order __minco_order) 0)
    ((:coef_yaw __coef_yaw) (make-array 0 :initial-element 0.0 :element-type :float))
    ((:duration_yaw __duration_yaw) (make-array 0 :initial-element 0.0 :element-type :float))
    )
   (send-super :init)
   (setq _bspline_degree (round __bspline_degree))
   (setq _traj_id (round __traj_id))
   (setq _start_time __start_time)
   (setq _real_traj_duration (float __real_traj_duration))
   (setq _knots __knots)
   (setq _pos_pts __pos_pts)
   (setq _minco_order (round __minco_order))
   (setq _coef_yaw __coef_yaw)
   (setq _duration_yaw __duration_yaw)
   self)
  (:bspline_degree
   (&optional __bspline_degree)
   (if __bspline_degree (setq _bspline_degree __bspline_degree)) _bspline_degree)
  (:traj_id
   (&optional __traj_id)
   (if __traj_id (setq _traj_id __traj_id)) _traj_id)
  (:start_time
   (&optional __start_time)
   (if __start_time (setq _start_time __start_time)) _start_time)
  (:real_traj_duration
   (&optional __real_traj_duration)
   (if __real_traj_duration (setq _real_traj_duration __real_traj_duration)) _real_traj_duration)
  (:knots
   (&optional __knots)
   (if __knots (setq _knots __knots)) _knots)
  (:pos_pts
   (&rest __pos_pts)
   (if (keywordp (car __pos_pts))
       (send* _pos_pts __pos_pts)
     (progn
       (if __pos_pts (setq _pos_pts (car __pos_pts)))
       _pos_pts)))
  (:minco_order
   (&optional __minco_order)
   (if __minco_order (setq _minco_order __minco_order)) _minco_order)
  (:coef_yaw
   (&optional __coef_yaw)
   (if __coef_yaw (setq _coef_yaw __coef_yaw)) _coef_yaw)
  (:duration_yaw
   (&optional __duration_yaw)
   (if __duration_yaw (setq _duration_yaw __duration_yaw)) _duration_yaw)
  (:serialization-length
   ()
   (+
    ;; int32 _bspline_degree
    4
    ;; int64 _traj_id
    8
    ;; time _start_time
    8
    ;; float64 _real_traj_duration
    8
    ;; float64[] _knots
    (* 8    (length _knots)) 4
    ;; geometry_msgs/Point[] _pos_pts
    (apply #'+ (send-all _pos_pts :serialization-length)) 4
    ;; uint8 _minco_order
    1
    ;; float32[] _coef_yaw
    (* 4    (length _coef_yaw)) 4
    ;; float32[] _duration_yaw
    (* 4    (length _duration_yaw)) 4
    ))
  (:serialize
   (&optional strm)
   (let ((s (if strm strm
              (make-string-output-stream (send self :serialization-length)))))
     ;; int32 _bspline_degree
       (write-long _bspline_degree s)
     ;; int64 _traj_id
#+(or :alpha :irix6 :x86_64)
       (progn (sys::poke _traj_id (send s :buffer) (send s :count) :long) (incf (stream-count s) 8))
#-(or :alpha :irix6 :x86_64)
       (cond ((and (class _traj_id) (= (length (_traj_id . bv)) 2)) ;; bignum
              (write-long (ash (elt (_traj_id . bv) 0) 0) s)
              (write-long (ash (elt (_traj_id . bv) 1) -1) s))
             ((and (class _traj_id) (= (length (_traj_id . bv)) 1)) ;; big1
              (write-long (elt (_traj_id . bv) 0) s)
              (write-long (if (>= _traj_id 0) 0 #xffffffff) s))
             (t                                         ;; integer
              (write-long _traj_id s)(write-long (if (>= _traj_id 0) 0 #xffffffff) s)))
     ;; time _start_time
       (write-long (send _start_time :sec) s) (write-long (send _start_time :nsec) s)
     ;; float64 _real_traj_duration
       (sys::poke _real_traj_duration (send s :buffer) (send s :count) :double) (incf (stream-count s) 8)
     ;; float64[] _knots
     (write-long (length _knots) s)
     (dotimes (i (length _knots))
       (sys::poke (elt _knots i) (send s :buffer) (send s :count) :double) (incf (stream-count s) 8)
       )
     ;; geometry_msgs/Point[] _pos_pts
     (write-long (length _pos_pts) s)
     (dolist (elem _pos_pts)
       (send elem :serialize s)
       )
     ;; uint8 _minco_order
       (write-byte _minco_order s)
     ;; float32[] _coef_yaw
     (write-long (length _coef_yaw) s)
     (dotimes (i (length _coef_yaw))
       (sys::poke (elt _coef_yaw i) (send s :buffer) (send s :count) :float) (incf (stream-count s) 4)
       )
     ;; float32[] _duration_yaw
     (write-long (length _duration_yaw) s)
     (dotimes (i (length _duration_yaw))
       (sys::poke (elt _duration_yaw i) (send s :buffer) (send s :count) :float) (incf (stream-count s) 4)
       )
     ;;
     (if (null strm) (get-output-stream-string s))))
  (:deserialize
   (buf &optional (ptr- 0))
   ;; int32 _bspline_degree
     (setq _bspline_degree (sys::peek buf ptr- :integer)) (incf ptr- 4)
   ;; int64 _traj_id
#+(or :alpha :irix6 :x86_64)
      (setf _traj_id (prog1 (sys::peek buf ptr- :long) (incf ptr- 8)))
#-(or :alpha :irix6 :x86_64)
      (setf _traj_id (let ((b0 (prog1 (sys::peek buf ptr- :integer) (incf ptr- 4)))
                  (b1 (prog1 (sys::peek buf ptr- :integer) (incf ptr- 4))))
              (cond ((= b1 -1) b0)
                     ((and (= b1  0)
                           (<= lisp::most-negative-fixnum b0 lisp::most-positive-fixnum))
                      b0)
                    ((= b1  0) (make-instance bignum :size 1 :bv (integer-vector b0)))
                    (t (make-instance bignum :size 2 :bv (integer-vector b0 (ash b1 1)))))))
   ;; time _start_time
     (send _start_time :sec (sys::peek buf ptr- :integer)) (incf ptr- 4)  (send _start_time :nsec (sys::peek buf ptr- :integer)) (incf ptr- 4)
   ;; float64 _real_traj_duration
     (setq _real_traj_duration (sys::peek buf ptr- :double)) (incf ptr- 8)
   ;; float64[] _knots
   (let (n)
     (setq n (sys::peek buf ptr- :integer)) (incf ptr- 4)
     (setq _knots (instantiate float-vector n))
     (dotimes (i n)
     (setf (elt _knots i) (sys::peek buf ptr- :double)) (incf ptr- 8)
     ))
   ;; geometry_msgs/Point[] _pos_pts
   (let (n)
     (setq n (sys::peek buf ptr- :integer)) (incf ptr- 4)
     (setq _pos_pts (let (r) (dotimes (i n) (push (instance geometry_msgs::Point :init) r)) r))
     (dolist (elem- _pos_pts)
     (send elem- :deserialize buf ptr-) (incf ptr- (send elem- :serialization-length))
     ))
   ;; uint8 _minco_order
     (setq _minco_order (sys::peek buf ptr- :char)) (incf ptr- 1)
   ;; float32[] _coef_yaw
   (let (n)
     (setq n (sys::peek buf ptr- :integer)) (incf ptr- 4)
     (setq _coef_yaw (instantiate float-vector n))
     (dotimes (i n)
     (setf (elt _coef_yaw i) (sys::peek buf ptr- :float)) (incf ptr- 4)
     ))
   ;; float32[] _duration_yaw
   (let (n)
     (setq n (sys::peek buf ptr- :integer)) (incf ptr- 4)
     (setq _duration_yaw (instantiate float-vector n))
     (dotimes (i n)
     (setf (elt _duration_yaw i) (sys::peek buf ptr- :float)) (incf ptr- 4)
     ))
   ;;
   self)
  )

(setf (get traj_utils::MixTraj :md5sum-) "71d249821d0b82ecfdcb6855ed84400e")
(setf (get traj_utils::MixTraj :datatype-) "traj_utils/MixTraj")
(setf (get traj_utils::MixTraj :definition-)
      "int32 bspline_degree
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

")



(provide :traj_utils/MixTraj "71d249821d0b82ecfdcb6855ed84400e")


