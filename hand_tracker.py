
import cv2
import mediapipe as mp


class HandTracker:

    def __init__(self, detection_confidence=0.7):

        self.mp_hands = mp.solutions.hands

        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            min_detection_confidence=detection_confidence,
            min_tracking_confidence=0.5
        )

        self.mp_draw = mp.solutions.drawing_utils

    def read(self, frame):

        height, width, _ = frame.shape

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        results = self.hands.process(rgb)

        fingers = [False, False, False, False]
        tip = None

        if results.multi_hand_landmarks:

            for hand_landmarks in results.multi_hand_landmarks:

                self.mp_draw.draw_landmarks(
                    frame,
                    hand_landmarks,
                    self.mp_hands.HAND_CONNECTIONS
                )

                landmarks = hand_landmarks.landmark

                # Index fingertip coordinates
                index_tip = landmarks[8]

                x = int(index_tip.x * width)
                y = int(index_tip.y * height)

                tip = (x, y)

                # Detect index, middle, ring and pinky fingers
                tips = [8, 12, 16, 20]
                pips = [6, 10, 14, 18]

                for i, (finger_tip, finger_pip) in enumerate(
                    zip(tips, pips)
                ):

                    fingers[i] = (
                        landmarks[finger_tip].y <
                        landmarks[finger_pip].y
                    )

        return tip, fingers

    def close(self):
        self.hands.close()
