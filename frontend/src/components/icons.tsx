import { Loader2, LucideProps, Plus } from "lucide-react"

export function Spinner(props: LucideProps) {
  return <Loader2 className="animate-spin" {...props} />
}

export function Google(props: LucideProps) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      {...props}
    >
      <path d="M21.8,10.5h-10v3h6.1c-0.4,2-2.2,3.5-4.6,3.5c-2.6,0-4.7-2.1-4.7-4.7s2.1-4.7,4.7-4.7c1.2,0,2.2,0.4,3,1.2l2-2 c-1.3-1.2-3-1.9-5-1.9c-4.1,0-7.5,3.4-7.5,7.5s3.4,7.5,7.5,7.5s7.5-3.4,7.5-7.5c0-0.5-0.1-1.1-0.2-1.6H21.8z" />
    </svg>
  )
}

export { Plus };

export const Icons = {
  spinner: Spinner,
  google: Google,
  plus: Plus,
};
