import React, { useState } from "react";
import ProductImageUpload from "./ProductImageUpload";
import { Button, Typography, IconButton, Dialog, DialogContent } from "@mui/material";
import { XIcon } from "lucide-react";
import { useDispatch } from "react-redux";
import { addNewProduct } from "@/store/AdminProductSlice";
import { uploadPhotosFor3d } from "@/store/AdminProduct3dSlice";
import { toast } from "sonner";
import Product3DStatus from "./Product3DStatus";

function Product3dUploader({ formData }) {
  const dispatch = useDispatch();

  const [selectedPhotos, setSelectedPhotos] = useState([]);
  const [statusDialogOpen, setStatusDialogOpen] = useState(false);
  const [productId, setProductId] = useState(null);

  const handleSelectedPhotos = async (photos) => {
    const newPhotos = photos.map((photo) => ({
      photo,
      preview: URL.createObjectURL(photo),
    }));

    setSelectedPhotos((prev) => [...prev, ...newPhotos]);
  };

  const handleRemovePhoto = (photoToRemove) => {
    setSelectedPhotos((prev) =>
      prev.filter((photo) => photo !== photoToRemove),
    );
  };

  const handleUploadAndProcess = async () => {
    try {
      const result = await dispatch(addNewProduct(formData)).unwrap();
      const newProductId = result?.product?.id;
      if (!newProductId) {
        toast.error("Impossible de récupérer l'ID du produit créé");
        return;
      }
      setProductId(newProductId);

      const photos = selectedPhotos.map(({ photo }) => photo);
      const res = await dispatch(
        uploadPhotosFor3d({
          productId: newProductId,
          photos,
        }),
      ).unwrap();

      if (res) {
        toast.success(res.data?.message || "Photos uploaded successfully");
        setStatusDialogOpen(true); // ouvre le dialog au lieu d'afficher inline
      }
    } catch (error) {
      console.error("Upload and process error:", error);
      toast.error("An error occurred during upload and processing");
    }
  };

  return (
    <div className="w-full">
      <ProductImageUpload
        handleSelectedPhotos={handleSelectedPhotos}
        multiple={true}
      />

      {selectedPhotos.length > 0 && (
        <div className="mt-6">
          <Typography variant="h6" className="!mb-3 !text-xl !font-semibold">
            Selected Photos ({selectedPhotos.length})
          </Typography>

          <div className="grid grid-cols-4 gap-3">
            {selectedPhotos.map((photo, index) => (
              <div
                key={index}
                className="relative aspect-square overflow-hidden rounded-xl border border-gray-200 bg-gray-100"
              >
                <img
                  src={photo.preview}
                  alt={photo.photo.name}
                  className="h-full w-full object-cover"
                />
                <IconButton
                  size="small"
                  onClick={() => handleRemovePhoto(photo)}
                  className="!absolute !right-1 !top-1 !h-7 !w-7 !bg-gray-500/80 !text-white hover:!bg-gray-700"
                >
                  <XIcon size={16} />
                </IconButton>
              </div>
            ))}
          </div>

          <div className="mt-4 space-y-1">
            {selectedPhotos.map(({ photo }, index) => (
              <div key={index} className="text-[15px] text-gray-800">
                {photo.name}{" "}
                <span className="text-gray-500">
                  ({(photo.size / (1024 * 1024)).toFixed(1)} MB)
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      <Button
        fullWidth
        variant="contained"
        onClick={handleUploadAndProcess}
        disabled={selectedPhotos.length < 8}
        className="!mt-6 !h-[52px] !rounded-lg !bg-blue-600 !text-base !font-semibold !normal-case hover:!bg-blue-700 disabled:!bg-gray-300"
      >
        Upload and Process
      </Button>

      <Dialog
        open={statusDialogOpen}
        onClose={() => setStatusDialogOpen(false)}
        maxWidth="sm"
        fullWidth
      >
        <DialogContent>
          <Product3DStatus
            productId={productId}
            regenerate={handleUploadAndProcess}
          />
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default Product3dUploader;