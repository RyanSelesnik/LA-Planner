
(cl:in-package :asdf)

(defsystem "traj_utils-msg"
  :depends-on (:roslisp-msg-protocol :roslisp-utils :geometry_msgs-msg
)
  :components ((:file "_package")
    (:file "Bspline" :depends-on ("_package_Bspline"))
    (:file "_package_Bspline" :depends-on ("_package"))
    (:file "MINCOTraj" :depends-on ("_package_MINCOTraj"))
    (:file "_package_MINCOTraj" :depends-on ("_package"))
    (:file "MixTraj" :depends-on ("_package_MixTraj"))
    (:file "_package_MixTraj" :depends-on ("_package"))
    (:file "PolyTraj" :depends-on ("_package_PolyTraj"))
    (:file "_package_PolyTraj" :depends-on ("_package"))
  ))