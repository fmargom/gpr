import { GerminatingPlate } from "@/components/ui";

export default function Loading() {
  return (
    <div className="mx-auto grid max-w-[88rem] gap-6 px-4 pt-16 pb-20 sm:px-8 md:grid-cols-2 xl:grid-cols-3">
      <GerminatingPlate />
      <GerminatingPlate />
      <GerminatingPlate />
    </div>
  );
}
