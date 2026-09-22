import { fetchProduct3dStatus } from "@/store/AdminProduct3dSlice";
import { useEffect, useRef } from "react";
import { useDispatch, useSelector } from "react-redux";
import Product3DViewer from "./Product3DViewer";

const POLL_INTERVAL_MS = 4000;

const LABELS = {
  uploading: "Uploading photos...",
  pending: "Waiting for processing...",
  processing: "3D reconstruction in progress...",
  done: "3D model ready",
  error: "An error occurred",
};

function Product3DStatus({ productId, regenerate }) {
  const dispatch = useDispatch();

  const {
    status,
    progress,
    urlGlb,
    error,
  } = useSelector((state) => state.adminProduct3d);

  const intervalRef = useRef(null);


  // --------------------------------------------------
  // Polling
  // --------------------------------------------------

  useEffect(() => {
    if (!productId) return;

    dispatch(fetchProduct3dStatus({ productId }));
    console.log("polling productId:", productId)

    intervalRef.current = setInterval(() => {
      dispatch(fetchProduct3dStatus({ productId }));
    }, POLL_INTERVAL_MS);

    return () => {
      clearInterval(intervalRef.current);
    };
  }, [productId, dispatch]);

  // --------------------------------------------------
  // Stop polling when finished
  // --------------------------------------------------

  useEffect(() => {
    if (status === "done" || status === "error") {
      clearInterval(intervalRef.current);
    }
  }, [status]);


  if (status === "idle") {
    return null;
  }

  // --------------------------------------------------
  // DONE
  // --------------------------------------------------

  if (status === "done") {
    console.log("url glb: ", urlGlb)
    return (
      <div className="min-h-screen bg-gray-50">
        <Product3DViewer
          urlGlb={urlGlb}
          regenerate={regenerate}
        />
      </div>
    );
  }

  // --------------------------------------------------
  // PROCESSING / PENDING / ERROR
  // --------------------------------------------------

  const currentProgress = Math.min(
    Math.max(progress || 0, 0),
    100
  );

  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center px-6">

      <div className="w-full max-w-2xl">

        {/* Header */}
        <div className="text-center mb-12">

          <p className="text-sm font-medium text-blue-600 mb-3">
            Product 3D
          </p>

          <h1 className="text-3xl font-semibold text-gray-900">
            3D Generation
          </h1>

          <p className="mt-3 text-gray-500">
            {LABELS[status] || status}
          </p>

        </div>

        {/* Progress card */}
        <div className="bg-white rounded-2xl border border-gray-200 shadow-sm p-8">

          {/* Steps */}
          <div className="flex items-center justify-between mb-10">

            {/* Upload */}
            <div className="flex flex-col items-center">

              <div
                className={`w-10 h-10 rounded-full flex items-center justify-center ${
                  status !== "uploading"
                    ? "bg-blue-600 text-white"
                    : "bg-blue-100 text-blue-600"
                }`}
              >
                ✓
              </div>

              <span className="mt-2 text-sm text-gray-600">
                Upload
              </span>

            </div>

            {/* Line */}
            <div className="flex-1 h-px bg-gray-200 mx-4" />

            {/* Processing */}
            <div className="flex flex-col items-center">

              <div
                className={`w-10 h-10 rounded-full flex items-center justify-center ${
                  status === "processing" || status === "pending"
                    ? "bg-blue-600 text-white"
                    : "bg-gray-200 text-gray-500"
                }`}
              >
                {status === "processing" || status === "pending"
                  ? `${Math.round(currentProgress)}%`
                  : "2"}
              </div>

              <span
                className={`mt-2 text-sm ${
                  status === "processing" || status === "pending"
                    ? "text-blue-600 font-medium"
                    : "text-gray-500"
                }`}
              >
                Processing
              </span>

            </div>

            {/* Line */}
            <div className="flex-1 h-px bg-gray-200 mx-4" />

            {/* Complete */}
            <div className="flex flex-col items-center">

              <div className="w-10 h-10 rounded-full bg-gray-200 text-gray-500 flex items-center justify-center">
                3
              </div>

              <span className="mt-2 text-sm text-gray-500">
                Complete
              </span>

            </div>

          </div>

          {/* Progress */}
          {(status === "pending" || status === "processing") && (
            <div>

              <div className="flex justify-between text-sm mb-2">
                <span className="text-gray-500">
                  Reconstruction progress
                </span>

                <span className="font-medium text-gray-900">
                  {currentProgress}%
                </span>
              </div>

              <div className="w-full h-3 bg-gray-100 rounded-full overflow-hidden">

                <div
                  className="h-full bg-blue-600 rounded-full transition-all duration-500"
                  style={{
                    width: `${currentProgress}%`,
                  }}
                />

              </div>

            </div>
          )}

          {/* Error */}
          {status === "error" && (
            <div className="rounded-lg bg-red-50 border border-red-200 p-4">
              <p className="text-sm text-red-600">
                {error || "An error occurred while generating the 3D model."}
              </p>
            </div>
          )}

        </div>

        {/* Information */}
        {(status === "pending" || status === "processing") && (
          <p className="text-center text-sm text-gray-400 mt-6">
            This may take a few moments. Please don't close this page.
          </p>
        )}

      </div>
    </div>
  );
}

export default Product3DStatus;